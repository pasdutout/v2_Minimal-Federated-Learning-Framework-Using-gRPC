# Minimal Federated Learning Framework Using gRPC

This repository contains the monolithic prototype of a minimal Federated
Learning framework. Participant objects hold numeric datasets, compute one
local model parameter, and return that parameter and its sample count to the
Coordinator. The Coordinator computes a sample-weighted average; no
machine-learning dependency is needed for this workflow. Since all objects
share one Python process, this prototype does not enforce data isolation.

## Architecture

```text
Management Client registers Participants
       ↓
Management Client creates a job
       ↓
User starts the job as a separate action
       ↓
Coordinator assigns one task to each Participant
       ↓
Participants calculate local parameters from local data
       ↓
Coordinator averages the local parameters
       ↓
Management Client displays the global parameter
```

The Management Client registers participants and creates jobs separately from
starting them. Once started, the Coordinator assigns tasks, invokes each
Participant in-process, collects the local parameters and sample counts, and
calculates the global parameter. This section describes the monolithic
implementation; the gRPC Coordinator work in progress is described below.

## Example

```text
Participant A: local data [10] → local parameter 10 (1 sample)
Participant B: local data [20, 30] → local parameter 25 (2 samples)
Participant C: local data [40, 50, 60] → local parameter 50 (3 samples)
```

The Coordinator weights each local parameter by its sample count:

```text
(10 × 1 + 25 × 2 + 50 × 3) / (1 + 2 + 3) = 35
```

Each Participant returns only its local parameter and sample count through the
workflow API. In this prototype, its data is held in a Participant object, but
all objects share one Python process; this demonstrates the intended data flow
without enforcing data isolation or privacy.


## Running

From the repository root:

```powershell
python -m src.main
python -m pytest
```

The CLI asks you to register participants by ID and enter each participant's
local numeric data as comma-separated values. Use the `create` action to create
a job, then the separate `start` action to run it. `status` displays the job
state and aggregated parameter.

To open the browser interface:

```powershell
python -m src.webapp
```

Then visit `http://127.0.0.1:5000` and run the experiment to view job creation,
task assignment, local parameter computation, result collection, and averaging.

Install the project dependencies first if needed:

```powershell
python -m pip install -r requirements.txt
```

## Distributed Coordinator (in progress)

The first distributed component is a Python gRPC Coordinator. Its Protocol
Buffers contract is in `proto/federated_learning.proto`, with generated Python
bindings in the same directory.

The Management Client registers Participants, creates a job, and starts it as
a separate action. The Coordinator creates one task per registered
Participant. Each Participant retrieves its task through `GetTrainingTask`
and submits its local numerical result and sample count through
`SubmitTrainingResult`. Once every result has arrived, the Coordinator
calculates the sample-weighted global parameter.

The Coordinator service, numerical Participant gRPC client, and Management
gRPC CLI are implemented and tested. The CLI registers Participants, creates a
job, starts it as a separate action, and queries status. The Coordinator and
Participants communicate through gRPC; Participant data is not sent to the
Coordinator.

Run the Coordinator:

```powershell
python -m src.coordinator.server
```

Run a Participant in another terminal. Its data is supplied to that local
process, not to the Coordinator:

```powershell
python -m src.participant.grpc_client --participant-id A --data 10
```

The Participant retries while waiting for registration or a task, computes
its local mean after pulling its task, submits the result, and exits. Start a
second Participant with a unique ID and its own `--data` values.

Run the Management CLI in another terminal:

```powershell
python -m src.management.grpc_client
```

Enter participant IDs `A` and `B`, then submit a blank ID to finish
registration. Create a job, then use the separate `start` action. Each
Participant computes and submits its result, then exits. Use `status` with the
job ID to view the final state and global parameter. With Participant A data
`10` and Participant B data `20,30`, the expected weighted result is `20`.

Run the tests, including the Coordinator RPC tests:

```powershell
python -m pytest
```

The Coordinator keeps its state in memory and listens on `127.0.0.1:50051`
without transport security. This server is for local development and testing,
not deployment. Tasks are currently claimed once when retrieved; recovery if a
Participant stops before submitting a result is not implemented. The
distributed Python implementation is a numerical prototype; the project still
requires a second programming language.
