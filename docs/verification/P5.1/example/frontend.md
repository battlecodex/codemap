# Read Codebase · frontend

Result · **ok**

Snapshot · S001 · Lane · local
Active · S002 · Current lane · local

## Static frontend evidence

- Candidate · /tickets/\[id\] → Page → TicketForm → TicketForm.submit → saveTicket → POST /tickets

| Source | Relation | Detail | Status | Saved location |
|---|---|---|---|---|
| app/\(desk\)/tickets/\[id\]/page.tsx | route | path=/tickets/\[id\] · → app/\(desk\)/tickets/\[id\]/page.tsx · Page | INFERRED | L2–4 |
| app/\(desk\)/tickets/\[id\]/page.tsx · Page | component |  | INFERRED | L3 |
| app/\(desk\)/tickets/\[id\]/page.tsx · Page | renders | → web/TicketForm.tsx · TicketForm | INFERRED | L3 |
| web/TicketForm.tsx · TicketForm | state | state=title · setter=setTitle | INFERRED | L4 |
| web/TicketForm.tsx · TicketForm.submit | guard | exit=return · state=title | INFERRED | L6 |
| web/TicketForm.tsx · TicketForm.submit | calls | reason=unique\_static\_binding · → web/client.ts · saveTicket | INFERRED | L7 |
| web/TicketForm.tsx · TicketForm | component |  | INFERRED | L9 |
| web/TicketForm.tsx · TicketForm | event | event=onSubmit · tag=form · → web/TicketForm.tsx · TicketForm.submit · form L9 | INFERRED | L9 |
| web/TicketForm.tsx · TicketForm | form | form L9 | EXTRACTED | L9 |
| web/TicketForm.tsx · TicketForm | event | event=onChange · tag=input · state=title · setter=setTitle · form L9 | INFERRED | L10 |
| web/TicketForm.tsx · TicketForm | field | tag=input · state=title · form L9 | INFERRED | L10 |
| web/TicketForm.tsx · TicketForm | validation | rule=required · form L9 | EXTRACTED | L10 |
| web/client.ts · saveTicket | request | client=fetch · method=POST · path=/tickets · unknown env, rewrite | INFERRED | L2–3 |

Showing 13 of 13 facts. Use JSON for all locations and evidence hashes.

- Static evidence from the selected snapshot. Current source and runtime were not checked.
- Routes and JSX owners are candidates. Events and calls do not prove execution or ordering.
- Guards are early exits. Validation attributes do not prove enforcement.
- HTTP clients are static candidates. Origin, environment, rewrites and backend matching are unverified.
- Only TS/TSX syntax is covered. Dynamic bindings, callbacks and client abstractions may be missing.
