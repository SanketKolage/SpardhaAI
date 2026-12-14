# Delegated source checks and explicit owner approval

The prepared draft import does not publish. The separate Admin → PYQ source
quality → Owner approval of prepared PYQs flow accepts 1–100 records from a
source-checked manifest, compares each with the immutable staged source identity,
official paper/final-key URLs and hashes, confirmed key option and the exact
current stored bilingual text/options/explanations. It excludes diagrams and
previously approved/withdrawn records. It previews the exact questions with
paper and key links before asking for owner acceptance of the documented
checks, commercial rights confirmation, and one explicit publication action.

Preview creates no writes. Publication rechecks every item and the preview digest
and uses a single DB transaction, preserving CandidateApproval provenance, year
filtering and the audit log. Changed, unprepared, or duplicate records reject the
whole batch. Never submit owner approvals on their behalf without actual approval.
Nothing here changes Razorpay, billing flags, email credentials or launch gates.
