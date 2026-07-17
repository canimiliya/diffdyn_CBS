# T002 runtime probe summary

T002 records runtime readiness only. It does not run the EECBS benchmark instance, APG training, db-CBS/db-LaCAM examples, CBS, APG, PPO, or animation.

- EECBS: built outside `third_party/` and its CLI help was printed.
- APG: its CartPole entrypoint is blocked by missing `casadi` in the project virtual environment.
- db-CBS and db-LaCAM: their external CMake configurations are blocked by missing Eigen3 in MSYS.
- K-CBS: its external CMake configuration is blocked because FindBoost cannot locate the required `system` component.
- mapf-visualizer: optional; no build was run because its Makefile writes inside the third-party source tree.

The generated CMake build directories are disposable probe products and are removed after their textual logs are retained.
