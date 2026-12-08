import csv,json,random,statistics
from scheduler import ROOT,Environment,make_instance,choose,run,MODEL_VERSION

SEED=42
TRAIN_DAYS=[0,2,3]
VALIDATION_DAYS=[5]
EPISODES=200
ALPHA=.1
GAMMA=.99
MIN_EPSILON=.05
DECAY=.98
PATIENCE=6

def validate(q,instances):
    rows=[run(data,'rl',q).metrics() for data in instances]

    hard=sum(
        r[k] for r in rows
        for k in [
            'ta_conflicts',
            'overcrowding',
            'room_conflicts',
            'unavailable_staff',
            'student_overlaps',
            'daily_limit_excess'
        ]
    )

    seating=sum(r['seating_shortfall'] for r in rows)
    shortfall=sum(r['supervision_shortfall'] for r in rows)
    workload=statistics.mean(r['workload_sd'] for r in rows)
    completion=statistics.mean(r['completion'] for r in rows)
    coverage=statistics.mean(r['state_coverage'] for r in rows)

    score=(hard,seating,shortfall,workload)

    return score,completion,workload,shortfall/len(rows),coverage

def train():
    rng=random.Random(SEED)
    scenario_rng=random.Random(SEED+1)
    q={}
    history=[]
    best_score=None
    best_episode=0
    waiting=0

    (ROOT/'models').mkdir(exist_ok=True)
    (ROOT/'results').mkdir(exist_ok=True)

    validation_instances=[
        make_instance(VALIDATION_DAYS,701,.12),
        make_instance(VALIDATION_DAYS,702,.25),
        make_instance(VALIDATION_DAYS,703,.45)
    ]

    for episode in range(1,EPISODES+1):
        outage=scenario_rng.uniform(.05,.5)
        seed=scenario_rng.randrange(10000,1000000)
        env=Environment(make_instance(TRAIN_DAYS,seed,outage))
        epsilon=max(MIN_EPSILON,DECAY**(episode-1))

        while not env.done:
            state=env.state()
            action=choose(q,state,rng,epsilon,training=True)
            reward,done=env.step(action)
            next_state=env.state()
            values=q.setdefault(state,[0.,0.,0.])
            target=reward if done else reward+GAMMA*max(q.get(next_state,[0.,0.,0.]))
            values[action]+=ALPHA*(target-values[action])

        m=env.metrics()

        row=dict(
            episode=episode,
            reward=round(env.reward,3),
            reward_per_task=round(env.reward/max(1,len(env.tasks)),6),
            epsilon=round(epsilon,4),
            workload_sd=m['workload_sd'],
            completion=m['completion'],
            training_shortfall=m['supervision_shortfall'],
            outage=round(outage,4),
            validation_completion='',
            validation_workload_sd='',
            validation_shortfall='',
            validation_coverage=''
        )

        print(f"Episode {episode}/{EPISODES} | Reward: {env.reward:.2f} | Epsilon: {epsilon:.3f} | Workload SD: {m['workload_sd']:.3f}")

        if episode%10==0:
            score,completion,workload,shortfall,coverage=validate(q,validation_instances)

            row['validation_completion']=round(completion,4)
            row['validation_workload_sd']=round(workload,4)
            row['validation_shortfall']=round(shortfall,4)
            row['validation_coverage']=round(coverage,4)

            print(f'Validation | Completion: {completion:.2f}% | Workload SD: {workload:.3f} | Shortfall: {shortfall:.2f}')

            if best_score is None or score<best_score:
                best_score=score
                best_episode=episode
                waiting=0

                model=dict(
                    version=MODEL_VERSION,
                    seed=SEED,
                    episode=episode,
                    alpha=ALPHA,
                    gamma=GAMMA,
                    q=q
                )

                (ROOT/'models/q_table.json').write_text(json.dumps(model,indent=2),encoding='utf-8')
                print('Best model saved')

            else:
                waiting+=1

        history.append(row)

        if episode>=60 and waiting>=PATIENCE:
            print(f'Early stopping at episode {episode}')
            break

    with (ROOT/'results/training_curves.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(history[0]))
        writer.writeheader()
        writer.writerows(history)

    model=json.loads((ROOT/'models/q_table.json').read_text())

    print('\nTraining finished')
    print('Best episode:',best_episode)
    print('Learned states:',len(model['q']))
    print('Model saved in models/q_table.json')

if __name__=='__main__':
    train()