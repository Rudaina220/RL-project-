import csv
from pathlib import Path
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parent

with (ROOT/'results/training_curves.csv').open() as f:
    rows=list(csv.DictReader(f))

episodes=[int(r['episode']) for r in rows]
rewards=[float(r['reward_per_task']) for r in rows]
epsilon=[float(r['epsilon']) for r in rows]
smoothed=[sum(rewards[max(0,i-9):i+1])/len(rewards[max(0,i-9):i+1]) for i in range(len(rewards))]

validation=[r for r in rows if r['validation_workload_sd']!='']
validation_episodes=[int(r['episode']) for r in validation]
workload=[float(r['validation_workload_sd']) for r in validation]
completion=[float(r['validation_completion']) for r in validation]
shortfall=[float(r['validation_shortfall']) for r in validation]

plt.figure(figsize=(10,6))
plt.plot(episodes,rewards,alpha=.4,label='Episode reward per task')
plt.plot(episodes,smoothed,linewidth=2,label='Moving average')
plt.xlabel('Episode')
plt.ylabel('Reward per task')
plt.title('Q-learning Training Curve')
plt.legend()
plt.grid(True)
plt.tight_layout()
plt.savefig(ROOT/'results/training_curves.png',dpi=150)
plt.close()

plt.figure(figsize=(10,6))
plt.plot(validation_episodes,workload,marker='o')
plt.xlabel('Episode')
plt.ylabel('Workload Standard Deviation')
plt.title('Validation Workload Fairness')
plt.grid(True)
plt.tight_layout()
plt.savefig(ROOT/'results/validation_workload.png',dpi=150)
plt.close()

plt.figure(figsize=(10,6))
plt.plot(validation_episodes,completion,marker='o')
plt.xlabel('Episode')
plt.ylabel('Completion Percentage')
plt.title('Validation Assignment Completion')
plt.grid(True)
plt.tight_layout()
plt.savefig(ROOT/'results/validation_completion.png',dpi=150)
plt.close()

plt.figure(figsize=(10,6))
plt.plot(validation_episodes,shortfall,marker='o')
plt.xlabel('Episode')
plt.ylabel('Unfilled Supervision Duties')
plt.title('Validation Supervision Shortfall')
plt.grid(True)
plt.tight_layout()
plt.savefig(ROOT/'results/validation_shortfall.png',dpi=150)
plt.close()

plt.figure(figsize=(10,6))
plt.plot(episodes,epsilon)
plt.xlabel('Episode')
plt.ylabel('Epsilon')
plt.title('Exploration Rate')
plt.grid(True)
plt.tight_layout()
plt.savefig(ROOT/'results/epsilon_decay.png',dpi=150)
plt.close()

print('All plots saved in the results folder.')