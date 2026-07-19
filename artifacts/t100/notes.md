# T100 notes

- T100 only defines `State2D`, `Control2D`, and `Trajectory`.
- No dynamics step or rollout was implemented.
- No velocity or acceleration clipping was implemented.
- No collision detection, SDF, motion primitive, search, CBS, APG, PPO, or animation was implemented.
- Input state and control lists are copied during trajectory construction.
- Adjacent state times must increase strictly but do not need to differ by exactly one.
- T101 was not started.
