import { Link } from "react-router-dom";

export const ADD_LINK = "inline-block rounded-md bg-syrup px-4 py-2 font-semibold text-white";

/** What an admin sees while there is nowhere for staff to check in. */
export default function OutletPrompt({ title, action }: { title: string; action: string }) {
  return (
    <div className="space-y-3 rounded-md bg-batter p-5">
      <p className="font-semibold">{title}</p>
      <p>{action}. Employees can be approved once one is active.</p>
      <Link to="/admin/outlets/new" className={ADD_LINK}>
        {action}
      </Link>
    </div>
  );
}
