# T104 notes

- T104 uses independent segment-to-AABB Euclidean distance checks.
- T103 SDF queries are not used as collision truth.
- Adjacent saved states define a piecewise-linear center path.
- Robot radius and safety margin are combined as an effective radius.
- Obstacle contact and map-boundary contact both count as collision.
- The checker detects safe endpoints whose connecting segment crosses a wall.
- It does not analytically verify the double integrator's quadratic within-step path.
- No dynamic collision, space-time constraint, robot-robot conflict, or T105 implementation was added.
