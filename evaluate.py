import csv,json,time,statistics,argparse
from scheduler import ROOT,make_instance,run,MODEL_VERSION
from tabulate import tabulate
from openpyxl import Workbook
from openpyxl.worksheet.table import Table,TableStyleInfo
from openpyxl.utils import get_column_letter

def save_excel(path,headers,rows):
    wb=Workbook()
    ws=wb.active
    ws.title=path.stem.capitalize()
    ws.append(headers)
    for row in rows:
        ws.append(list(row))
    if ws.max_row>1:
        table=Table(displayName='ResultsTable',ref=ws.dimensions)
        table.tableStyleInfo=TableStyleInfo(name='TableStyleMedium9',showRowStripes=True)
        ws.add_table(table)
    for col in ws.columns:
        width=max(len(str(cell.value or '')) for cell in col)+4
        ws.column_dimensions[get_column_letter(col[0].column)].width=width
    ws.freeze_panes='A2'
    wb.save(path)

def export(env,out):
    out.mkdir(parents=True,exist_ok=True)
    for name,rows,headers in [
        ('seating',env.seats,['Day','Start','End','Course','Student','Room']),
        ('invigilation',env.duties,['Day','Start','End','Course','Room','Staff'])
    ]:
        data=[]
        for j,*rest in rows:
            e=env.exams[j]
            data.append([e[k] for k in ['day','start','end','course']]+rest)
        save_excel(out/f'{name}.xlsx',headers,data)

def main():
    p=argparse.ArgumentParser()
    group=p.add_mutually_exclusive_group()
    group.add_argument('--input',help='Custom instance JSON')
    group.add_argument('--all-days',action='store_true')
    args=p.parse_args()
    start=time.perf_counter()
    out=ROOT/'results'
    out.mkdir(exist_ok=True)
    model=json.loads((ROOT/'models/q_table.json').read_text())

    if model.get('version')!=MODEL_VERSION:
        raise ValueError('Old Q-table detected. Run python train.py first.')

    q=model['q']

    if args.input or args.all_days:
        if args.input:
            with open(args.input) as f:
                data=json.load(f)
            out=out/'custom'
        else:
            data=make_instance(list(range(7)),201,.12)
            out=out/'all_days'

        out.mkdir(parents=True,exist_ok=True)
        env=run(data,'rl',q)
        metrics=env.metrics()
        export(env,out)
        elapsed=time.perf_counter()-start

        rows=[[k.replace('_',' ').title(),v] for k,v in metrics.items()]
        rows.append(['Saved Model Episode',model['episode']])
        rows.append(['Learned States',len(q)])
        rows.append(['Execution Time (Seconds)',round(elapsed,2)])

        summary=tabulate(rows,headers=['Metric','Value'],tablefmt='grid')
        print('\nFULL SCHEDULE RESULTS\n' if args.all_days else '\nCUSTOM SCHEDULE RESULTS\n')
        print(summary)

        (out/'evaluation_summary.txt').write_text(summary,encoding='utf-8')

        save_excel(out/'evaluation.xlsx',['Metric','Value'],rows)

        with (out/'evaluation.csv').open('w',newline='') as f:
            w=csv.writer(f)
            w.writerow(['Metric','Value'])
            w.writerows(rows)

        print(f'\nAll results saved in: {out}')
        return

    cases=[
        ('small',[4],.12),
        ('medium',[1,6],.12),
        ('large',[1,4,6],.12),
        ('staff_outage',[1,4,6],.45)
    ]
    records=[]
    print('Evaluation days: Nov 8, 11, 14')
    print('Evaluation seeds: 201, 202, 203, 204, 205')
    print('Staff availability and student registrations are simulated.')

    for name,days,outage in cases:
        for seed in [201,202,203,204,205]:
            data=make_instance(days,seed,outage)
            for method in ['greedy','q_learning']:
                env=run(data,'greedy' if method=='greedy' else 'rl',q)
                records.append(dict(case=name,seed=seed,model=method,**env.metrics()))

    with (out/'evaluation.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)

    save_excel(out/'evaluation.xlsx',list(records[0]),[list(r.values()) for r in records])

    table=[]
    for name,_,_ in cases:
        for method in ['greedy','q_learning']:
            rows=[r for r in records if r['case']==name and r['model']==method]

            def mean(key):
                return statistics.mean(r[key] for r in rows)

            def sd(key):
                return statistics.stdev(r[key] for r in rows)

            table.append([
                name.replace('_',' ').title(),
                'Q-learning' if method=='q_learning' else 'Greedy',
                f"{mean('completion'):.2f} +/- {sd('completion'):.2f}",
                f"{mean('workload_sd'):.3f} +/- {sd('workload_sd'):.3f}",
                round(mean('seating_shortfall'),2),
                round(mean('supervision_shortfall'),2),
                round(mean('reward'),2)
            ])

    headers=['Scenario','Algorithm','Completion %','Workload SD','Missing Seats','Missing Duties','Reward']
    lines=['\nEVALUATION RESULTS (MEAN +/- SD)\n']
    lines.append(tabulate(table,headers=headers,tablefmt='grid'))
    save_excel(out/'evaluation_comparison.xlsx',headers,table)

    constraints=[
        ('TA Conflicts','ta_conflicts'),
        ('Hall Overcrowding','overcrowding'),
        ('Room Conflicts','room_conflicts'),
        ('Unavailable Staff','unavailable_staff'),
        ('Student Overlaps','student_overlaps'),
        ('Daily Limit Excess','daily_limit_excess')
    ]
    constraint_table=[]

    for label,key in constraints:
        greedy=sum(r[key] for r in records if r['model']=='greedy')
        rl=sum(r[key] for r in records if r['model']=='q_learning')
        constraint_table.append([label,greedy,rl])

    lines.append('\nCONSTRAINT VIOLATIONS (TOTAL)\n')
    lines.append(tabulate(constraint_table,headers=['Constraint','Greedy','Q-learning'],tablefmt='grid'))
    save_excel(out/'constraints.xlsx',['Constraint','Greedy','Q-learning'],constraint_table)

    coverage_table=[]
    for name,_,_ in cases:
        rows=[r['state_coverage'] for r in records if r['case']==name and r['model']=='q_learning']
        coverage_table.append([name.replace('_',' ').title(),round(statistics.mean(rows),2)])

    lines.append('\nQ-LEARNING STATE COVERAGE\n')
    lines.append(tabulate(coverage_table,headers=['Scenario','Known State %'],tablefmt='grid'))

    env=run(make_instance([1,4,6],201,.12),'rl',q)
    export(env,out)
    elapsed=time.perf_counter()-start

    lines.append(f'\nSaved model episode: {model["episode"]}')
    lines.append(f'Learned states: {len(q)}')
    lines.append(f'Execution time: {elapsed:.2f} seconds')

    summary='\n'.join(lines)
    print(summary)
    (out/'evaluation_summary.txt').write_text(summary,encoding='utf-8')
    print(f'\nAll results saved in: {out}')

if __name__=='__main__':
    main()