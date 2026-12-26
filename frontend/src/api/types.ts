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
};

export type Admin = { id: number; full_name: string; phone: string; status: Status };
