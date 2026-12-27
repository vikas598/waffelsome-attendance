import type { RequestStatus } from "../api/types";

/** The word carries the meaning; the colour only helps. */
export const REQUEST_STATUS: Record<RequestStatus, { label: string; style: string }> = {
  pending: { label: "Waiting for admin", style: "text-warn" },
  approved: { label: "Approved", style: "text-good" },
  rejected: { label: "Rejected", style: "text-bad" },
  cancelled: { label: "Cancelled", style: "text-syrup/70" },
};
