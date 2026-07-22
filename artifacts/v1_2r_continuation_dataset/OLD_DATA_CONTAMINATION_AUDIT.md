# Old data contamination audit

The historical `artifacts/v1_2_continuation_dataset/` directory is retained unchanged and is not read as a formal-data source by V1-2R.
V1-2R formal rows are generated into a new directory from the APG task manifest and the single frozen budget.
The old A/E reason tokens, budget-escalation chunks, and missing pre-Pilot lock are recorded as historical limitations, not repaired in place.
