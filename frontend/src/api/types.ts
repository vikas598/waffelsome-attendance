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

export type Admin = { id: number; full_name: string; phone: string; status: Status };

export type DayRecord = {
  attendance_date: string;
  outlet_name: string;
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

export type Today = {
  attendance_date: string;
  timezone: string;
  server_now: string;
  action: "check_in" | "check_out" | "none";
  blocked_reason: string | null;
  outlet: { name: string; radius_m: number } | null;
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
