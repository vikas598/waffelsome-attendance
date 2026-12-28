import { Link } from "react-router-dom";

import { buttonClass } from "../components/ui";
/** What an admin sees while there is nowhere for staff to check in. */
export default function OutletPrompt({ title, action }: { title: string; action: string }) {
  return (
    <div className="space-y-3 rounded-md border border-line bg-tint p-5">
      <p className="font-semibold">{title}</p>
      <p>{action}. Employees can be approved once one is active.</p>
      <Link to="/admin/outlets/new" className={buttonClass()}>
        {action}
      </Link>
    </div>
  );
}
