# T101 notes

- T101 implements the analytic discrete planar double integrator.
- Position uses `p + v * dt + 0.5 * a * dt**2`; velocity uses `v + a * dt`.
- All dynamics calculations remain in PyTorch and preserve autograd.
- No NumPy conversion, `detach`, `torch.no_grad`, or per-batch-element loop is used.
- No velocity or acceleration limit, clipping, or normalization is implemented.
- No collision detection, motion primitive, search, CBS, APG, or PPO code is implemented.
- T102 was not started.
