# RL Exam Seating & Invigilation Scheduling

## Requirements

- Python 3.11
- Docker (optional)

## Run Locally

Install dependencies:

```bash
pip install -r requirements.txt
```

Convert the PDF dataset:

```bash
python extract_data.py
```

Train the Q-learning agent:

```bash
python train.py
```

Evaluate the trained model:

```bash
python evaluate.py
```

Generate the complete exam schedule:

```bash
python evaluate.py --all-days
```

Generate training and validation graphs:

```bash
python plot_results.py
```

All generated outputs are saved in the `results/` directory.

## Run with Docker

Build the image after converting the dataset and training the model:

```bash
docker build -t exam-rl:final .
```

Run the container:

```bash
docker run --rm exam-rl:final
```

The container loads the trained Q-table and evaluates the model without retraining.