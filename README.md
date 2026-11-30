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
calculates the global parameter. This is still a monolithic application; the
next phase will move the components into independent gRPC services.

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

Install the test dependency first if needed:

```powershell
python -m pip install -r requirements.txt
```

## Future evolution

The next phase will transform the Coordinator, Participants, and Management
Client into independent services communicating through gRPC and Protocol
Buffers. gRPC is not implemented in this prototype.
