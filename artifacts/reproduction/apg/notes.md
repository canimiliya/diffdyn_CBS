# T004 APG CartPole reproduction notes

Final mode: `minimal_forward_backward` (path B). The official training entrypoint was attempted first but its public CLI lacks an epoch, batch-size, or output-directory override. Its default 200-epoch run writes training products inside the third-party repository, so it cannot be safely shortened or redirected without modifying official configuration or source. The attempt also exposed an unconditional `scikit-learn` dependency through the shared drone dataset import; its complete output is retained in `official_help_stderr.log`.

The successful script imports only the official `CartpoleDynamics` and `Net`, fixes NumPy/PyTorch seed 7, runs four policy-to-dynamics rollout steps, computes a scalar state loss, calls backward, validates finite nonzero gradients, and runs one SGD step. It does not copy APG source or reimplement the CartPole dynamics.

Python 3.10.20 runs in `.venv-apg-runtime`; CasADi 3.7.2 and other dependencies are installed there. PyTorch 2.9.1 is temporarily imported read-only from the existing `drones` environment because the isolated PyTorch pip installation stalled after dependency resolution. Execution used CPU.

No third-party source was modified and no APG source was copied into this project. The APG repository has no confirmed license file (`NO_LICENSE_FILE_FOUND`); this task only imports and runs official code. This result proves a minimal official differentiable CartPole chain is executable, not that APG outperforms PPO or that this project's APG method is effective.
