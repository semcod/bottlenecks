# Session scope

SESSION_EXECUTION_AUTHORIZATION under the owner's request to continue
Atlas r6.86 and the existing PLF-26200 grant owner-chat-20261231T0722Z.
Limit edits to this ticket and tests/test_resource_parity.py.
Independent validation and publication remain separate.

## Independent review follow-up

The default suite now checks report integrity and swapped units in all four
transports without an optional import. Run the separate ApiFit gate with
PYTHONPATH=src python tests/test_resource_parity.py in the project environment
with the approved wheel. Missing ApiFit makes this command fail. The OneDev
profile covers the native suite. ApiFit evidence is local.
