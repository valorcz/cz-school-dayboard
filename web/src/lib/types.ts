export interface Period {
  number: number;
  start: string;
  end: string;
}

export interface Lesson {
  start: string;
  end: string;
  subject: string;
  teacher?: string | null;
  room?: string | null;
  group?: string | null;
  is_changed?: boolean;
  is_cancelled?: boolean;
  note?: string | null;
  code?: string | null;
}

export interface SchoolEvent {
  id: string;
  title: string;
  start: string;
  end: string;
  description?: string | null;
  created_by?: string | null;
}

export interface FamilyEvent {
  id: string;
  uid?: string | null;
  title: string;
  start: string;
  end: string;
  all_day?: boolean;
  description?: string | null;
  location?: string | null;
  source?: "family";
  calendar_name?: string;
}

export interface FamilyCalendarData {
  fetched_at?: string;
  name: string;
  events: FamilyEvent[];
  error?: string | null;
}

export interface HomeworkItem {
  id: number;
  title: string;
  text: string;
  done: boolean;
  due?: string | null;
  progress?: number | null;
  teacher?: string | null;
  created?: string | null;
  course_id?: number | null;
  subject?: string | null;
  course_code?: string | null;
}

export interface ExamItem {
  id: number;
  title: string;
  start: string;
  end: string;
  subject?: string | null;
  kind?: string | null;
  teacher?: string | null;
  description?: string | null;
}

export interface MessageSummary {
  id: number;
  subject: string;
  sender: string;
  sent: string;
  preview: string;
  unread: boolean;
  archived?: boolean;
}

export interface BodyNode {
  text?: string;
  tag?: string;
  href?: string;
  children?: BodyNode[];
}

export interface MessageDetail {
  id: number;
  subject: string;
  sender: string;
  recipients: string;
  sent: string;
  body: BodyNode[];
  body_text: string;
}

export interface EventMessageLink {
  message_id: number;
  subject: string;
  sender: string;
  sent: string;
  score: number;
  reasons: string[];
}

export interface PaymentRequest {
  title: string;
  amount: string;
  currency: string;
  is_paid: boolean;
}

export interface PaymentsData {
  paid: string;
  remaining: string;
  overpaid: string;
  currency: string;
  requests: PaymentRequest[];
}

export interface GradeItem {
  id: number;
  mark: string;
  weight?: number | null;
  category: string;
  topic: string;
  teacher: string;
  entered: string;
  course_id?: number | null;
  subject?: string | null;
}

export interface SubjectSummary {
  course_id: number | null;
  name: string;
  code: string;
  teacher: string;
  attendance_percent?: number | null;
  average: number | null;
  marks: string[];
}

export interface GradesData {
  term?: string | null;
  grades: GradeItem[];
  subject_summaries: SubjectSummary[];
}

export interface WeatherCurrent {
  time?: string | null;
  temp?: number | null;
  feels_like?: number | null;
  weather_code?: number | null;
  label?: string;
  icon?: string;
  wind_kmh?: number | null;
  precip_mm?: number | null;
  is_day?: boolean;
}

export interface WeatherDaily {
  date: string;
  weather_code?: number | null;
  label?: string;
  icon?: string;
  temp_min?: number | null;
  temp_max?: number | null;
  feels_min?: number | null;
  feels_max?: number | null;
  precip_mm?: number | null;
  precip_prob?: number | null;
  wind_max_kmh?: number | null;
  uv_index_max?: number | null;
  precip_hours?: number[];
  snow_hours?: number[];
  sunrise?: string | null;
  sunset?: string | null;
}

export interface WeatherHourSlot {
  hour: number;
  time: string;
  temp?: number | null;
  feels_like?: number | null;
  precip_prob?: number | null;
  precip_mm?: number | null;
  weather_code?: number | null;
  label?: string;
  icon?: string;
  wind_kmh?: number | null;
}

export interface AlojzForecast {
  heading?: string;
  primary_label: string;
  primary_text: string;
  secondary_label?: string | null;
  secondary_text?: string | null;
  source_url: string;
}

export interface WeatherData {
  fetched_at?: string;
  city?: string;
  open_meteo?: {
    city?: string;
    current?: WeatherCurrent;
    daily?: WeatherDaily[];
    hourly_by_date?: Record<string, WeatherHourSlot[]>;
  } | null;
  alojz?: AlojzForecast | null;
  errors?: Record<string, string>;
}

export interface TimetableHistory {
  periods: Period[];
  lessons: Lesson[];
  retention_days?: number;
}

export interface DashboardData {
  schema_version: number;
  generated_at: string;
  synced_at?: string | null;
  school: string;
  school_name?: string;
  base_url: string;
  timetable: {
    periods: Period[];
    lessons: Lesson[];
  };
  timetable_history?: TimetableHistory;
  events: SchoolEvent[];
  homework: HomeworkItem[];
  exams: ExamItem[];
  inbox: MessageSummary[];
  messages: Record<string, MessageDetail>;
  event_links: Record<string, EventMessageLink[]>;
  payments: PaymentsData | null;
  grades: GradesData | null;
  weather: WeatherData | null;
  family_calendar?: FamilyCalendarData | null;
  errors: Record<string, string>;
}
