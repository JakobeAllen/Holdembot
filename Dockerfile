# Competition-ready Dockerfile for Texas Hold'em Poker Bot
# Compatible with dtaing11/Texas-HoldEm-Infrastructure

FROM python:3.9-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy all bot files
COPY *.py ./
COPY *.json ./

# Create logs directory
RUN mkdir -p logs

# Environment variables (override with docker run -e)
ENV API_KEY=dev
ENV TABLE=table-1
ENV PLAYER=MyBot
ENV SERVER_URL=ws://host.docker.internal:8080

# Run competition adapter
CMD python competition_adapter.py ${API_KEY} ${TABLE} ${PLAYER} ${SERVER_URL}
