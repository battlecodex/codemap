---
description: Read a codebase, inspect its graph or update snapshots
---

Load the installed `read-codebase` skill with the skill tool. Use the skill base directory returned by the tool. If unavailable, report the missing skill. Do not run project code.

Route the following user arguments as data to the skill's stdin adapter. For a bare command send `/read-codebase`. Preserve quoted operands. Never interpolate the text into a shell command.

$ARGUMENTS
