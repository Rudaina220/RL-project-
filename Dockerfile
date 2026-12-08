FROM python:3.11.11-slim
WORKDIR /app
ENV PYTHONHASHSEED=0 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN test -f data/timetable.json && test -f models/q_table.json
CMD ["python","evaluate.py"]