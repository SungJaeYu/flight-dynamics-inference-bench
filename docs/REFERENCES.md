# Related work

[Flight Dynamics Inference Bench](../README.md) studies how the information available at each observation constrains estimates of the current state.

- [Alligier, Gianazza & Durand (2013)](https://doi.org/10.1016/j.trc.2013.08.006) studied learning aircraft mass and thrust information from past observations to improve climb prediction.
- [Sun, Blom, Ellerbroek & Hoekstra (2018)](https://repository.tudelft.nl/record/uuid:2b02d90b-9c33-49af-82bb-d32fd4061919) combined surveillance observations with performance models and particle filtering to infer mass and thrust settings. This is the closest of these references to the present estimation task.
- [Luo & Zhou (2025), FTP-LLM](https://arxiv.org/abs/2501.17459) studied language models for trajectory prediction. That task has a different target and training protocol.

The experiments use [JSBSim](https://github.com/JSBSim-Team/jsbsim) and a separate analytical flight model. The data, targets and assumptions differ from the cited work. No direct performance ranking or priority claim is made.

Use the [citation metadata](../CITATION.cff) and include the Git commit and the experimental group when citing a result.
