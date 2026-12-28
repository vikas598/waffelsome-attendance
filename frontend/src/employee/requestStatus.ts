import type { RequestStatus } from "../api/types";
import type { Tone } from "../components/ui";

/** The word carries the meaning; the colour only helps. */
export const REQUEST_STATUS: Record<RequestStatus, { label: string; tone: Tone }> = {
  pending: { label: "Waiting for admin", tone: "warn" },
  approved: { label: "Approved", tone: "good" },
  rejected: { label: "Rejected", tone: "bad" },
  cancelled: { label: "Cancelled", tone: "neutral" },
};
