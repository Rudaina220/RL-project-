import json,random,math
from collections import defaultdict,Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parent
STAFF=[f'P{i:02}' for i in range(1,41)]
MODEL_VERSION=2

def overlap(a,b):
    return a[0]==b[0] and a[1]<b[2] and b[1]<a[2]

def student_issues(regs):
    overlaps=sum(overlap(a,b) for slots in regs.values() for i,a in enumerate(slots) for b in slots[i+1:])
    excess=sum(max(0,n-2) for slots in regs.values() for n in Counter(s[0] for s in slots).values())
    return overlaps,excess

def bucket(value,limits):
    return sum(value>=limit for limit in limits)

def make_instance(days,seed,outage=.12):
    rows=json.loads((ROOT/'data/timetable.json').read_text())
    caps={}
    groups=defaultdict(list)
    rng=random.Random(seed)

    for r in rows:
        caps[r['room']]=max(caps.get(r['room'],0),r['students'])
        if r['day'] in days:
            groups[(r['day'],r['start'],r['end'],r['course'])].append(r)

    exams=[]
    for k,rs in sorted(groups.items()):
        exams.append(dict(
            day=k[0],
            start=k[1],
            end=k[2],
            course=k[3],
            rooms=sorted(set(r['room'] for r in rs)),
            students=[f'{k}-{i}' for i in range(sum(r['students'] for r in rs))]
        ))

    unavailable={p:[] for p in STAFF}

    for slot in sorted({(e['day'],e['start'],e['end']) for e in exams}):
        for p in STAFF:
            if rng.random()<outage:
                unavailable[p].append(slot)

    return dict(exams=exams,capacities=caps,staff=STAFF,unavailable=unavailable)

class Environment:
    def __init__(self,data,fairness=.15):
        self.data=data
        self.fairness=fairness
        self.exams=sorted(data['exams'],key=lambda e:(e['day'],e['start'],e['course']))
        self.tasks=[]
        self.seats=[]
        self.duties=[]
        self.busy=defaultdict(list)
        self.occupied=defaultdict(list)
        self.count=Counter()
        self.loads=Counter()
        self.processed=Counter()
        self.missing=0
        self.reward=0.
        self.i=0
        self.phase=False
        self.cached=None
        self.future_pressure=Counter()
        self.remaining_slots=Counter()
        self.eligible={}
        self.staff_scores={}
        self.seat_options=[]
        self.seen_states=0
        self.decisions=0

        regs=defaultdict(list)

        for j,e in enumerate(self.exams):
            for s in e['students']:
                regs[s].append(self.slot(j))
                self.tasks.append(('seat',j,s))

        self.overlaps,self.daily_excess=student_issues(regs)
        self.seat_total=len(self.tasks)
        self.prepare()

    def slot(self,j):
        e=self.exams[j]
        return e['day'],e['start'],e['end']

    def prepare(self):
        if self.i==len(self.tasks) and not self.phase:
            self.phase=True

            for (j,r),n in sorted(self.count.items()):
                for _ in range(math.ceil(n/30)):
                    self.tasks.append(('staff',j,r))

            for kind,j,r in self.tasks[self.i:]:
                self.remaining_slots[self.slot(j)]+=1

            for slot,n in sorted(self.remaining_slots.items()):
                available=[
                    p for p in self.data['staff']
                    if not any(overlap(slot,s) for s in self.data['unavailable'].get(p,[]))
                ]

                self.eligible[slot]=available

                for p in available:
                    self.future_pressure[p]+=n/max(1,len(available))

        self.done=self.i==len(self.tasks)
        self.cached=None

    def candidates(self):
        if self.cached is not None:
            return self.cached

        kind,j,item=self.tasks[self.i]
        slot=self.slot(j)
        options=[]

        if kind=='seat':
            for r in self.exams[j]['rooms']:
                if any(other!=j and overlap(slot,self.slot(other)) for other in self.occupied[r]):
                    continue

                left=self.data['capacities'][r]-self.count[j,r]

                if left>0:
                    options.append((r,left,self.count[j,r]))

            self.seat_options=options

            keys=(
                lambda x:(x[1],x[0]),
                lambda x:(-x[1],x[0]),
                lambda x:(x[2]%30==0,-x[2],x[1],x[0])
            )

        else:
            self.staff_scores={}

            for p in self.eligible.get(slot,[]):
                if any(overlap(slot,s) for s in self.busy[p]):
                    continue

                pressure=max(0,self.future_pressure[p])
                risk=0.

                for future,n in self.remaining_slots.items():
                    if future!=slot and n>0 and overlap(slot,future):
                        available=self.eligible[future]
                        if p in available:
                            risk+=n/max(1,len(available))

                options.append((p,self.loads[p],pressure,risk))
                self.staff_scores[p]=(self.loads[p],pressure,risk)

            keys=(
                lambda x:(x[1],x[0]),
                lambda x:(x[2]+2*x[3],x[1],x[0]),
                lambda x:(x[1]+x[2]+2*x[3],x[0])
            )

        choices=[min(options,key=k)[0] if options else None for k in keys]
        self.cached=choices,len(options)
        return self.cached

    def state(self):
        if self.done:
            return 'terminal'

        kind,j,item=self.tasks[self.i]
        choices,n=self.candidates()

        if kind=='seat':
            remaining=len(self.exams[j]['students'])-self.processed[j]
            capacity=sum(x[1] for x in self.seat_options)
            ratio=remaining/max(1,capacity)
            count=min(n,3)
            demand=bucket(ratio,[.5,.9,1.01])
            different=int(len(set(choices))>1)
            block=int(any(self.count[j,r]%30!=0 for r in choices if r is not None))

            return f'seat:{count}:{demand}:{different}:{block}'

        if n==0:
            return 'staff:empty'

        slot=self.slot(j)
        loads=[self.staff_scores[p][0] for p in choices if p is not None]
        pressures=[self.staff_scores[p][1] for p in choices if p is not None]
        risks=[self.staff_scores[p][2] for p in choices if p is not None]

        availability=bucket(n,[5,15,30])
        spread=bucket(max(loads)-min(loads),[1,3])
        pressure=bucket(max(pressures)-min(pressures),[.5,2])
        scarcity=bucket(self.remaining_slots[slot]/max(1,n),[.5,1])
        risk=int(max(risks)>0)
        different=int(len(set(choices))>1)

        return f'staff:{availability}:{spread}:{pressure}:{scarcity}:{risk}:{different}'

    def step(self,a):
        kind,j,item=self.tasks[self.i]
        choice=self.candidates()[0][a]
        reward=0.

        if kind=='seat':
            self.processed[j]+=1

        if choice is None:
            self.missing+=1
            reward=-10.

        elif kind=='seat':
            reward=1.

            if self.count[j,choice]==0:
                self.occupied[choice].append(j)

            if self.count[j,choice]%30==0:
                reward-=.2

            self.count[j,choice]+=1
            self.seats.append((j,item,choice))

        else:
            reward=-self.fairness*(2*self.loads[choice]+1)
            self.loads[choice]+=1
            self.busy[choice].append(self.slot(j))
            self.duties.append((j,item,choice))

        if kind=='staff':
            slot=self.slot(j)
            available=self.eligible[slot]
            self.remaining_slots[slot]-=1

            for p in available:
                self.future_pressure[p]-=1/max(1,len(available))

        self.i+=1
        self.prepare()
        self.reward+=reward

        return reward,self.done

    def metrics(self):
        counts=Counter((j,r) for j,s,r in self.seats)
        filled=Counter((j,r) for j,r,p in self.duties)
        assigned=defaultdict(list)
        ta=0
        unavailable=0

        for j,r,p in self.duties:
            slot=self.slot(j)
            ta+=sum(overlap(slot,t) for t in assigned[p])
            assigned[p].append(slot)
            unavailable+=sum(overlap(slot,t) for t in self.data['unavailable'].get(p,[]))

        room_conflicts=sum(
            overlap(self.slot(a),self.slot(b))
            for js in self.occupied.values()
            for i,a in enumerate(js)
            for b in js[i+1:]
        )

        required=sum(math.ceil(n/30) for n in counts.values())
        short=sum(max(0,math.ceil(n/30)-filled[j,r]) for (j,r),n in counts.items())
        workloads=[self.loads[p] for p in self.data['staff']]
        avg=sum(workloads)/max(1,len(workloads))
        sd=math.sqrt(sum((x-avg)**2 for x in workloads)/max(1,len(workloads)))

        return dict(
            ta_conflicts=ta,
            overcrowding=sum(n>self.data['capacities'][r] for (j,r),n in counts.items()),
            room_conflicts=room_conflicts,
            unavailable_staff=unavailable,
            student_overlaps=self.overlaps,
            daily_limit_excess=self.daily_excess,
            seats_filled=len(self.seats),
            seats_required=self.seat_total,
            seating_shortfall=self.seat_total-len(self.seats),
            duties_filled=len(self.duties),
            duties_required=required,
            supervision_shortfall=short,
            completion=round(100*(len(self.seats)+len(self.duties))/max(1,self.seat_total+required),2),
            workload_sd=round(sd,3),
            reward=round(self.reward,3),
            state_coverage=round(100*self.seen_states/max(1,self.decisions),2)
        )

def choose(q,s,rng,epsilon=0,training=False):
    values=q.get(s,[0.,0.,0.])

    if training and rng.random()<epsilon:
        return rng.randrange(3)

    best=max(values)
    actions=[a for a in range(3) if values[a]==best]

    return rng.choice(actions) if training else actions[0]

def run(data,policy,q=None,seed=42,fairness=.15):
    env=Environment(data,fairness)
    rng=random.Random(seed)
    q=q if q is not None else {}

    while not env.done:
        if policy=='greedy':
            action=0
        else:
            state=env.state()
            env.decisions+=1
            env.seen_states+=int(state in q)
            action=choose(q,state,rng)

        env.step(action)

    return env