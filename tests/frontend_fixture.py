"""Static TSX inputs, never installed or executed."""


def tickets():
    return {
        "app/(desk)/tickets/[id]/page.tsx": """import {TicketForm as Editor} from "../../../../web/exports"
export default function Page() {
  return <Editor />
}
""",
        "web/exports.ts": 'export {TicketForm} from "./TicketForm"\n',
        "web/TicketForm.tsx": """import {useState} from "react"
import {saveTicket as save} from "./client"
export function TicketForm() {
  const [title, setTitle] = useState("")
  async function submit(e: Event) {
    if (!title.trim()) return
    await save(title)
  }
  return <form onSubmit={submit}>
    <input value={title} required onChange={e => setTitle(e.target.value)} />
    <button type="submit">Save</button>
  </form>
}
""",
        "web/client.ts": """export function saveTicket(title: string) {
  return fetch(`${process.env.API}/tickets?token=PRIVATE_SENTINEL`,
    {method: "POST", body: title})
}
""",
    }
