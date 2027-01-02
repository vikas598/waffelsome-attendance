export type Role = "admin" | "employee";
export type Status = "pending" | "active" | "rejected" | "suspended" | "deactivated";

export type Me = {
  id: number;
  full_name: string;
  phone: string;
  role: Role;
  status: Status;
  must_change_password: boolean;
  employee_code: string | null;
  /** A link that works for an hour, or null if there is no photo. */
  photo_url: string | null;
};

export type Profile = {
  outlet_name: string | null;
  shift_name: string | null;
  joining_date: string | null;
};

/** The photo check-ins are to be compared with. */
export type FacePhoto = {
  status: "pending" | "approved" | "rejected" | null;
  photo_url: string | null;
  admin_note: string | null;
};

export type AdminFacePhoto = {
  /** Null for an employee who has not sent one. */
  id: number | null;
  employee_id: number;
  employee_name: string;
  employee_code: string;
  photo_url: string | null;
  sent_at: string | null;
  decided_at: string | null;
};

/** "record" keeps the results for admins and changes nothing for staff. */
export type FaceCheckMode = "off" | "record" | "on";

export type FaceResults = {
  connected: boolean;
  days: number;
  match_pct: number;
  lowest_same: number | null;
  highest_different: number | null;
  outlets: {
    outlet_id: number;
    outlet_name: string;
    face_check: FaceCheckMode;
    matched: number;
    not_matched: number;
    not_checked: number;
    to_review: number;
    wrongly_matched: number;
    wrongly_not_matched: number;
  }[];
};

export type Outlet = {
  id: number;
  name: string;
  address: string;
  latitude: number;
  longitude: number;
  radius_m: number;
  shift_policy_id: number | null;
  is_active: boolean;
  face_check: FaceCheckMode;
  employee_count: number;
};

export type ShiftPolicy = {
  id: number;
  name: string;
  required_minutes: number;
  red_below_pct: number;
  is_default: boolean;
};

export type EmployeeItem = {
  id: number;
  full_name: string;
  phone: string;
  status: Status;
  employee_code: string | null;
  joining_date: string | null;
  outlet_id: number | null;
  outlet_name: string | null;
  photo_url: string | null;
};

export type Assignment = {
  id: number;
  outlet_id: number;
  outlet_name: string;
  is_temporary: boolean;
  start_date: string;
  end_date: string | null;
};

export type EmployeeDetail = EmployeeItem & {
  /** May check in and out at any active outlet. */
  any_outlet: boolean;
  left_on: string | null;
  /** The server's current attendance day. */
  today: string;
  assignments: Assignment[];
  shift_overrides: {
    shift_policy_id: number;
    name: string;
    start_date: string;
    end_date: string | null;
  }[];
  salaries: { monthly_amount: number; effective_from: string; reason: string }[];
  /** Sent after a move that leaves an outlet with too many people on leave. */
  warnings?: string[];
};

export type Admin = {
  id: number;
  full_name: string;
  phone: string;
  status: Status;
  photo_url: string | null;
};

export type DayRecord = {
  attendance_date: string;
  outlet_name: string;
  /** Only when they checked out at another outlet. */
  check_out_outlet_name: string | null;
  status: "open" | "completed" | "incomplete";
  check_in_at: string;
  check_out_at: string | null;
  required_minutes: number;
  /** Null while the session is open. */
  worked_minutes: number | null;
  short_minutes: number | null;
  overtime_minutes: number | null;
  colour: "red" | "orange" | "green" | null;
};

/** The dates of a month with no check-in that were leave or absence. */
export type Calendar = {
  today: string;
  days: { date: string; mark: "paid_leave" | "unpaid_leave" | "absent" }[];
};

export type Today = {
  attendance_date: string;
  timezone: string;
  server_now: string;
  action: "check_in" | "check_out" | "none";
  blocked_reason: string | null;
  outlet: { name: string; radius_m: number } | null;
  any_outlet: boolean;
  required_minutes: number | null;
  on_leave: boolean;
  session: DayRecord | null;
};

export type RequestStatus = "pending" | "approved" | "rejected" | "cancelled";

export type Leave = {
  id: number;
  start_date: string;
  end_date: string;
  reason: string | null;
  status: RequestStatus;
  admin_note: string | null;
  created_at: string;
  days: { date: string; is_paid: boolean }[];
  can_cancel: boolean;
};

export type LeaveOverview = {
  balance: { month: string; allowance: number; used: number; paid_left: number };
  requests: Leave[];
};

export type LeavePreview = { days: number; paid: number; unpaid: number };

export type AdminLeave = {
  id: number;
  employee_id: number;
  employee_name: string;
  employee_code: string;
  start_date: string;
  end_date: string;
  reason: string | null;
  status: RequestStatus;
  admin_note: string | null;
  override_reason: string | null;
  paid: number;
  unpaid: number;
  limit: number;
  days: {
    date: string;
    outlet_name: string | null;
    others_on_leave: number;
    full: boolean;
    worked: boolean;
  }[];
};

export type Correction = {
  id: number;
  type: "missed_checkin" | "missed_checkout";
  attendance_date: string;
  check_in_at: string | null;
  check_out_at: string | null;
  reason: string;
  status: RequestStatus;
  admin_note: string | null;
};

export type AdminCorrection = Correction & {
  employee_id: number;
  employee_name: string;
  employee_code: string;
  timezone: string;
  recorded_check_in_at: string | null;
  recorded_check_out_at: string | null;
};

export type Alert = {
  id: number;
  type: string;
  message: string;
  /** The ids and dates it is about. */
  data?: Record<string, unknown>;
  created_at: string;
  read_at: string | null;
};

export type AdminDay = DayRecord & {
  id: number;
  employee_id: number;
  employee_name: string;
  employee_code: string;
  source: "app" | "correction";
  check_in_distance_m: number | null;
  check_out_distance_m: number | null;
  has_photo: boolean;
  /** Null when face checking was off. */
  face: {
    result: "matched" | "not_matched" | "not_checked";
    similarity: number | null;
    /** False when there was no approved photo to compare with. */
    compared_with_photo: boolean;
    same_person: boolean | null;
    reviewed_by: string | null;
    reviewed_at: string | null;
  } | null;
  corrections: {
    type: Correction["type"];
    reason: string;
    approved_by: string;
    approved_at: string;
  }[];
};

export type AdminAttendance = {
  timezone: string;
  start: string;
  end: string;
  rows: AdminDay[];
  has_more: boolean;
};

export type EmployeeMonth = {
  employee_id: number;
  employee_name: string;
  employee_code: string;
  outlet_id: number;
  outlet_name: string;
  attendance_days: number;
  full_shift_days: number;
  paid_leave_days: number;
  unpaid_leave_days: number;
  absent_days: number;
  incomplete_days: number;
  worked_minutes: number;
  required_minutes: number;
  short_minutes: number;
  overtime_minutes: number;
  net_minutes: number;
  monthly_salary: number;
  salary_earned: number;
  /** Everything deducted. `short_deduction` is the part of it for short time. */
  deduction: number;
  short_deduction: number;
  payable: number;
  payroll_divisor: number;
};

export type MySummary = { month: string; finalized: boolean; figures: EmployeeMonth | null };

export type Payroll = {
  month: string;
  finalized: boolean;
  ended: boolean;
  rows: EmployeeMonth[];
  totals: { salary_earned: number; deduction: number; payable: number };
  waiting: {
    kind: "leave" | "missed check-in" | "missed checkout";
    employee_name: string;
    date: string;
  }[];
};

export type Performance = { month: string; finalized: boolean; rows: EmployeeMonth[] };

export type Balance = {
  attendance_days: number;
  incomplete_days: number;
  short_minutes: number;
  overtime_minutes: number;
  net_minutes: number;
};

type Person = { employee_id: number; employee_name: string; employee_code: string };

export type Dashboard = {
  month: string;
  finalized: boolean;
  today: {
    date: string;
    employees: number;
    active_outlets: number;
    present: number;
    on_leave: number;
    not_in: number;
    pending_approvals: number;
    pending_leaves: number;
    pending_corrections: number;
  };
  company: Balance;
  outlets: (Balance & { outlet_id: number; outlet_name: string })[];
  best_percent: number | null;
  best: (Person & { full_shift_days: number; expected_days: number })[];
  overtime_leaders: (Person & { overtime_minutes: number })[];
};

export type Settings = {
  checkout_cutoff_hours: number;
  paid_leaves_per_month: number;
  max_leaves_per_outlet: number;
  payroll_divisor: number;
  media_retention_days: number;
  face_match_pct: number;
};

export type SyncJob = {
  id: number;
  tab: string;
  record_key: string;
  status: "pending" | "failed";
  attempts: number;
  last_error: string | null;
  last_attempt_at: string | null;
  created_at: string;
};

export type SheetSync = { connected: boolean; waiting: number; failed: number; jobs: SyncJob[] };

export type AuditEntry = {
  id: number;
  created_at: string;
  actor_name: string | null;
  action: string;
  entity: string;
  entity_id: number;
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
  reason: string | null;
};

export type AuditLog = {
  items: AuditEntry[];
  total: number;
  page: number;
  page_size: number;
  actors: { id: number; name: string }[];
  actions: string[];
};
