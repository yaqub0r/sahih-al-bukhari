# Reuse authenticated upstream captures within one operation

Current capture and semantic review remain fresh. During an upstream evidence
traversal only, a historical capture that has passed its exact original validator
may be reused in the same active operation. The key binds the actual validator,
method, storage policy and exact sidecar. Every hit rechecks the complete raw-file
and live-authority-prefix seal, including all recursively enrolled dependencies.
Any drift, ownership change, validator replacement or registered output fails
closed and poisons both caches. Returned objects are copied, and original host
and DAG validators are restored when the operation ends. Nothing persists as
validation authority. No semantic judgment is cached or invented.

This addresses repeated reconstruction of identical upstream host records.
It does not weaken capture provenance, independent review, uncertainty, exact
material equality, current closure, projection review or publication gates.
