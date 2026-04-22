# Backend Event Pipeline Guide

This backend implements a scalable, event-driven architecture for recommendations. The API stays fast, Kafka carries events, a trigger engine decides when to run the agent, and the agent worker produces recommendation actions consumed by the API for the UI.

## Architecture overview

```mermaid
flowchart LR
   UI[Frontend UI] -->|HTTP /api| API[FastAPI API]
   API -->|events| KAFKA[(Kafka)]

   KAFKA -->|cart-events,user-events,order-events| TRIGGER[Trigger Engine]
   TRIGGER -->|agent.tasks.v1| KAFKA

   KAFKA -->|agent.tasks.v1| WORKER[Agent Worker]
   WORKER -->|agent.actions.v1| KAFKA

   KAFKA -->|agent.actions.v1| API
   API -->|/api/recommendations| UI
```

## Kafka high-level design

```mermaid
flowchart TB
  subgraph Clients
    API_PROD[API Producer
    main.py]
    TRIGGER_CONS[Trigger Consumer
    run_trigger_agent.py]
    WORKER_CONS[Agent Worker Consumer
    run_agent_worker.py]
    API_CONS[API Consumer
    main.py]
  end

  subgraph KafkaCluster[Kafka Cluster]
    ZK[ZooKeeper]
    B1[Kafka Broker 1]
    B2[Kafka Broker 2]
    B3[Kafka Broker 3]
    ZK --> B1
    ZK --> B2
    ZK --> B3
  end

  API_PROD -->|cart-events
user-events
order-events
payment-events| B1
  TRIGGER_CONS -->|consume cart/user/order events| B2
  TRIGGER_CONS -->|produce agent.tasks.v1| B2
  WORKER_CONS -->|consume agent.tasks.v1| B3
  WORKER_CONS -->|produce agent.actions.v1| B3
  API_CONS -->|consume agent.actions.v1| B1
```

## Dataflow and decisioning

1. User action hits the API (add to cart, order, etc.).
2. API publishes a standardized event to Kafka and returns immediately.
3. Trigger engine consumes cart/user/order events and updates per-user intent signals.
4. When thresholds and cooldown rules pass, a task is emitted to `agent.tasks.v1`.
5. Agent worker consumes the task, calls the LangChain agent, and emits `agent.actions.v1`.
6. The API consumes `agent.actions.v1`, stores the latest recommendations per user, and exposes them via `/api/recommendations`.

## Where the behavior lives

### API producer (FastAPI)

- [main.py](main.py)
- Accepts user-facing API requests.
- Maintains in-memory cart state for demo endpoints.
- Publishes standardized events to Kafka using the event envelope.
- Consumes `agent.actions.v1` and exposes recommendations through the API.

### Event envelope helper

- [core/events/schema.py](core/events/schema.py)
- Builds metadata for every event:
  - event_id
  - idempotency_key
  - event_type
  - user_id
  - occurred_at
  - schema_version
  - trace_id
  - payload

### Topic constants

- [core/kafka/topics.py](core/kafka/topics.py)
- Centralizes topic names for producers and consumers.

### Trigger engine

- [core/agents/trigger_engine.py](core/agents/trigger_engine.py)
- Consumes normalized user/cart/order events.
- Tracks per-user intent signals:
  - cart_value
  - cart_items
  - last_task_at
  - recent_actions
- Emits a task only when the current rules pass:
  - cart_items >= 2
  - cart_value >= 100.0
  - cooldown satisfied (no task in last 900 seconds)

### Trigger runner

- [scripts/run_trigger_agent.py](scripts/run_trigger_agent.py)
- Kafka consumer over cart-events, order-events, user-events.
- Normalizes legacy and envelope events.
- Feeds events into TriggerEngine.
- Publishes resulting tasks to `agent.tasks.v1`.

### Agent worker

- [scripts/run_agent_worker.py](scripts/run_agent_worker.py)
- Kafka consumer over `agent.tasks.v1`.
- Calls the LangChain agent using live context.
- Emits action events to `agent.actions.v1`.
- Logs execution time and output size for observability.

### LangChain recommender agent

- [core/utils/recommender_agent.py](core/utils/recommender_agent.py)
- Uses Groq LLM and a tool to fetch the product catalog.
- Tool returns only `name`, `price`, and `category`.
- System prompt is in [core/prompts/recommender_agent.py](core/prompts/recommender_agent.py).

## Kafka producers and consumers in this project

### Producers

- API producer in [main.py](main.py) emits:
  - `cart-events`
  - `user-events`
  - `order-events`
  - `payment-events`
- Agent worker in [scripts/run_agent_worker.py](scripts/run_agent_worker.py) emits:
  - `agent.actions.v1`

### Consumers

- Trigger runner in [scripts/run_trigger_agent.py](scripts/run_trigger_agent.py) consumes:
  - `cart-events`
  - `user-events`
  - `order-events`
- Agent worker in [scripts/run_agent_worker.py](scripts/run_agent_worker.py) consumes:
  - `agent.tasks.v1`
- API in [main.py](main.py) consumes:
  - `agent.actions.v1` for recommendations

## Observability

- Agent worker logs:
  - execution time per recommendation
  - output size
- API logs:
  - recommendation updates per user
- Add on-demand tracing using `trace_id` from the event envelope.

## How to run locally

From the backend folder:

1. Start API server
   - uvicorn main:app --reload

2. Start trigger engine service
   - python scripts/run_trigger_agent.py

3. Start agent worker service
   - python scripts/run_agent_worker.py

## Scaling notes

- Keep API, trigger engine, and agent worker in separate processes.
- Use separate consumer groups for trigger engine and worker.
- Partition Kafka topics by `user_id` to preserve per-user ordering.
- Next steps: add Redis/Postgres for idempotency, DLQ, and consumer lag metrics.
