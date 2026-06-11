# Parallel Mode Network Architecture

This document explains the network connection flow and architecture of the "Parallel Mode" feature in IntenseRP.

## Overview

Parallel Mode allows the application to handle multiple requests concurrently by utilizing multiple browser instances and accounts. It consists of a multi-slot architecture where each slot represents a specific driver instance (and its associated browser/account).

## Key Components

- **ParallelDriversManager**: Responsible for the lifecycle (start, stop, crash monitoring) of multiple driver instances.
- **RuntimeExecutionSlot**: An abstraction representing a single driver lane. Each slot has a unique ID, a label, and a reference to its driver.
- **RequestQueue**: Each slot maintains its own asynchronous queue of pending requests.
- **Worker**: A dedicated task for each slot that consumes requests from the queue and executes them through the driver.
- **API Server (FastAPI)**: Routes incoming OpenAI-compatible requests to the appropriate slot based on the requested model and the current load.

## Visual Flow: Request Lifecycle

The following diagram illustrates how a single request travels from the client to a specific parallel slot and back.

```mermaid
sequenceDiagram
    participant C as Client (e.g., SillyTavern)
    participant API as API Server (FastAPI)
    participant LB as Slot Selector
    participant Q as RequestQueue (Slot X)
    participant W as Worker (Slot X)
    participant D as Driver (Slot X)
    participant B as Browser (Account X)

    C->>API: POST /v1/chat/completions
    API->>LB: _resolve_request_slot(model)
    LB-->>API: Target Slot (Least Loaded)
    API->>Q: Put QueueEntry
    Note over Q,W: Request is queued if Slot is busy
    Q-->>W: Get QueueEntry
    W->>D: generate_response(messages, ...)
    D->>B: Automate UI / Intercept RPC
    B-->>D: Raw Stream Chunks
    D-->>W: Normalized Stream Chunks
    W-->>API: Put response_queue (SSE format)
    API-->>C: SSE stream (data: {...})
```

## Network Architecture (Multi-Slot Fan-out)

In Parallel Mode, the API server acts as a load balancer for multiple internal driver "lanes".

```mermaid
graph TD
    Client1[Client Request A] --> API[API Server]
    Client2[Client Request B] --> API
    
    API --> LB[Load Balancer / Slot Selector]
    
    subgraph Parallel Runtime Slots
        direction LR
        LB --> Slot1[Slot: DeepSeek 1]
        LB --> Slot2[Slot: DeepSeek 2]
        LB --> Slot3[Slot: AI Studio 1]
        
        Slot1 --> Q1[Queue 1]
        Slot2 --> Q2[Queue 2]
        Slot3 --> Q3[Queue 3]
        
        Q1 --> W1[Worker 1]
        Q2 --> W2[Worker 2]
        Q3 --> W3[Worker 3]
        
        W1 --> D1[Driver 1]
        W2 --> D2[Driver 2]
        W3 --> D3[Driver 3]
    end
    
    D1 --> B1[Browser: DeepSeek Acc 1]
    D2 --> B2[Browser: DeepSeek Acc 2]
    D3 --> B3[Browser: AI Studio Acc 1]

    style API fill:#f9f,stroke:#333,stroke-width:2px
    style LB fill:#bbf,stroke:#333,stroke-width:2px
```

## Load Balancing Logic

The `API` class implements a "least loaded" strategy in `_select_execution_slot_for_provider`:
1. **Filtering**: Identifies all running slots for the requested provider.
2. **Load Calculation**: Calculates load for each slot (`queued requests` + `1 if currently processing`).
3. **Selection**:
   - Picks the slot(s) with the minimum load.
   - If multiple slots have the same minimum load, it favors slots that haven't been used yet.
   - Finally, it uses a Round Robin / LRU approach among the least-loaded slots to ensure even distribution.

## Parallelization Types

1. **Multi-Provider Parallelism**: Running different providers (e.g., DeepSeek and AI Studio) simultaneously.
2. **Full Parallelization (Multi-Account)**: Running multiple instances of the *same* provider using different credentials managed via `EceManager`.
3. **Request Queue Parallelization**: Allowing the API to accept and queue multiple requests instead of blocking with a "busy" error.


---

