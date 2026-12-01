PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS audit_event;
DROP TABLE IF EXISTS game_attempt;
DROP TABLE IF EXISTS game_session;
DROP TABLE IF EXISTS game_assignment;
DROP TABLE IF EXISTS game;
DROP TABLE IF EXISTS consent;
DROP TABLE IF EXISTS health_session;
DROP TABLE IF EXISTS incident;
DROP TABLE IF EXISTS absence_notice;
DROP TABLE IF EXISTS pickup_person;
DROP TABLE IF EXISTS event_rsvp;
DROP TABLE IF EXISTS event;
DROP TABLE IF EXISTS notification;
DROP TABLE IF EXISTS message;
DROP TABLE IF EXISTS thread_participant;
DROP TABLE IF EXISTS message_thread;
DROP TABLE IF EXISTS announcement;
DROP TABLE IF EXISTS daily_care;
DROP TABLE IF EXISTS attendance;
DROP TABLE IF EXISTS observation;
DROP TABLE IF EXISTS material_requirement;
DROP TABLE IF EXISTS lesson_media;
DROP TABLE IF EXISTS ai_generation;
DROP TABLE IF EXISTS lesson;
DROP TABLE IF EXISTS module;
DROP TABLE IF EXISTS payment;
DROP TABLE IF EXISTS invoice;
DROP TABLE IF EXISTS fee_plan;
DROP TABLE IF EXISTS enrolment;
DROP TABLE IF EXISTS guardian_child;
DROP TABLE IF EXISTS child;
DROP TABLE IF EXISTS classroom;
DROP TABLE IF EXISTS user;
DROP TABLE IF EXISTS centre;
DROP TABLE IF EXISTS tenant;

CREATE TABLE tenant (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  plan TEXT NOT NULL DEFAULT 'growth',
  status TEXT NOT NULL DEFAULT 'active',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE centre (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tenant_id INTEGER NOT NULL REFERENCES tenant(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  address TEXT,
  phone TEXT,
  email TEXT,
  registration TEXT,
  hours TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE user (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tenant_id INTEGER REFERENCES tenant(id) ON DELETE CASCADE,
  centre_id INTEGER REFERENCES centre(id) ON DELETE CASCADE,
  role TEXT NOT NULL CHECK (role IN ('platform_admin','centre_admin','teacher','parent')),
  first_name TEXT NOT NULL,
  last_name TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE,
  phone TEXT,
  password_hash TEXT NOT NULL,
  job_title TEXT,
  status TEXT NOT NULL DEFAULT 'active',
  last_login_at TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE classroom (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  centre_id INTEGER NOT NULL REFERENCES centre(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  age_group TEXT NOT NULL,
  capacity INTEGER NOT NULL DEFAULT 18,
  teacher_id INTEGER REFERENCES user(id),
  room TEXT,
  colour TEXT NOT NULL DEFAULT 'purple',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE child (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tenant_id INTEGER NOT NULL REFERENCES tenant(id) ON DELETE CASCADE,
  centre_id INTEGER NOT NULL REFERENCES centre(id) ON DELETE CASCADE,
  classroom_id INTEGER REFERENCES classroom(id),
  first_name TEXT NOT NULL,
  last_name TEXT NOT NULL,
  dob TEXT NOT NULL,
  age_group TEXT,
  gender TEXT,
  photo TEXT,
  allergies TEXT,
  medical_notes TEXT,
  emergency_contact TEXT,
  photo_consent INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'active',
  enrolled_on TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE guardian_child (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES user(id) ON DELETE CASCADE,
  child_id INTEGER NOT NULL REFERENCES child(id) ON DELETE CASCADE,
  relationship TEXT NOT NULL DEFAULT 'Guardian',
  is_primary INTEGER NOT NULL DEFAULT 0,
  verified INTEGER NOT NULL DEFAULT 1,
  authorised_pickup INTEGER NOT NULL DEFAULT 1,
  UNIQUE(user_id, child_id)
);

CREATE TABLE enrolment (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  child_id INTEGER NOT NULL REFERENCES child(id) ON DELETE CASCADE,
  classroom_id INTEGER NOT NULL REFERENCES classroom(id),
  fee_plan_id INTEGER REFERENCES fee_plan(id),
  start_date TEXT NOT NULL,
  end_date TEXT,
  status TEXT NOT NULL DEFAULT 'active'
);

CREATE TABLE fee_plan (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tenant_id INTEGER NOT NULL REFERENCES tenant(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  amount_cents INTEGER NOT NULL,
  billing_cycle TEXT NOT NULL DEFAULT 'monthly',
  description TEXT,
  status TEXT NOT NULL DEFAULT 'active'
);

CREATE TABLE invoice (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  child_id INTEGER NOT NULL REFERENCES child(id) ON DELETE CASCADE,
  period TEXT NOT NULL,
  description TEXT NOT NULL,
  amount_cents INTEGER NOT NULL,
  due_date TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'due',
  issued_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE payment (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  invoice_id INTEGER NOT NULL REFERENCES invoice(id) ON DELETE CASCADE,
  amount_cents INTEGER NOT NULL,
  method TEXT NOT NULL DEFAULT 'EFT',
  reference TEXT,
  paid_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  recorded_by INTEGER REFERENCES user(id)
);

CREATE TABLE module (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  centre_id INTEGER NOT NULL REFERENCES centre(id) ON DELETE CASCADE,
  classroom_id INTEGER REFERENCES classroom(id),
  title TEXT NOT NULL,
  theme TEXT,
  term TEXT,
  age_group TEXT,
  objective TEXT,
  description TEXT,
  status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','review','published','archived')),
  version INTEGER NOT NULL DEFAULT 1,
  created_by INTEGER REFERENCES user(id),
  published_at TEXT,
  start_date TEXT,
  end_date TEXT,
  colour TEXT NOT NULL DEFAULT 'purple',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE lesson (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  module_id INTEGER NOT NULL REFERENCES module(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  description TEXT,
  day_label TEXT,
  resources TEXT,
  home_activity TEXT,
  teacher_notes TEXT,
  position INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE material_requirement (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  module_id INTEGER NOT NULL REFERENCES module(id) ON DELETE CASCADE,
  child_id INTEGER REFERENCES child(id) ON DELETE CASCADE,
  classroom_id INTEGER REFERENCES classroom(id),
  item TEXT NOT NULL,
  quantity TEXT,
  due_date TEXT,
  status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','ready','alternative')),
  acknowledged_at TEXT,
  acknowledged_by INTEGER REFERENCES user(id)
);

CREATE TABLE lesson_media (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  module_id INTEGER NOT NULL REFERENCES module(id) ON DELETE CASCADE,
  lesson_id INTEGER REFERENCES lesson(id) ON DELETE CASCADE,
  kind TEXT NOT NULL CHECK (kind IN ('link','upload')),
  title TEXT NOT NULL,
  url TEXT,
  file_path TEXT,
  mime_type TEXT,
  created_by INTEGER REFERENCES user(id),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE ai_generation (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  centre_id INTEGER NOT NULL REFERENCES centre(id) ON DELETE CASCADE,
  module_id INTEGER NOT NULL REFERENCES module(id) ON DELETE CASCADE,
  kind TEXT NOT NULL CHECK (kind IN ('lesson','content','game')),
  prompt TEXT NOT NULL,
  title TEXT NOT NULL,
  summary TEXT,
  payload TEXT NOT NULL DEFAULT '{}',
  status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','applied','discarded')),
  applied_ref TEXT,
  model TEXT,
  created_by INTEGER REFERENCES user(id),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE observation (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  child_id INTEGER NOT NULL REFERENCES child(id) ON DELETE CASCADE,
  teacher_id INTEGER NOT NULL REFERENCES user(id),
  domain TEXT NOT NULL,
  milestone TEXT NOT NULL,
  level TEXT NOT NULL DEFAULT 'emerging' CHECK (level IN ('not_yet','emerging','developing','demonstrated')),
  note TEXT,
  context TEXT,
  next_step TEXT,
  evidence TEXT,
  status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','released')),
  released_at TEXT,
  observed_on TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE attendance (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  child_id INTEGER NOT NULL REFERENCES child(id) ON DELETE CASCADE,
  day TEXT NOT NULL,
  check_in TEXT,
  check_out TEXT,
  status TEXT NOT NULL DEFAULT 'expected' CHECK (status IN ('expected','present','absent','late','collected')),
  recorded_by INTEGER REFERENCES user(id),
  notes TEXT,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(child_id, day)
);

CREATE TABLE daily_care (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  child_id INTEGER NOT NULL REFERENCES child(id) ON DELETE CASCADE,
  day TEXT NOT NULL,
  entry_type TEXT NOT NULL,
  detail TEXT NOT NULL,
  recorded_by INTEGER REFERENCES user(id),
  logged_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE announcement (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  centre_id INTEGER NOT NULL REFERENCES centre(id) ON DELETE CASCADE,
  classroom_id INTEGER REFERENCES classroom(id),
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  created_by INTEGER REFERENCES user(id),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE message_thread (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  centre_id INTEGER NOT NULL REFERENCES centre(id) ON DELETE CASCADE,
  subject TEXT NOT NULL,
  thread_type TEXT NOT NULL DEFAULT 'direct' CHECK (thread_type IN ('direct','class')),
  created_by INTEGER REFERENCES user(id),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  last_message_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE thread_participant (
  thread_id INTEGER NOT NULL REFERENCES message_thread(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES user(id) ON DELETE CASCADE,
  last_read_at TEXT,
  PRIMARY KEY (thread_id, user_id)
);

CREATE TABLE message (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  thread_id INTEGER NOT NULL REFERENCES message_thread(id) ON DELETE CASCADE,
  sender_id INTEGER NOT NULL REFERENCES user(id),
  body TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE notification (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES user(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  body TEXT,
  link TEXT,
  kind TEXT NOT NULL DEFAULT 'info',
  read_at TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE event (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  centre_id INTEGER NOT NULL REFERENCES centre(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  description TEXT,
  start_at TEXT NOT NULL,
  end_at TEXT,
  location TEXT,
  audience TEXT NOT NULL DEFAULT 'all',
  requires_rsvp INTEGER NOT NULL DEFAULT 0,
  created_by INTEGER REFERENCES user(id),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE event_rsvp (
  event_id INTEGER NOT NULL REFERENCES event(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES user(id) ON DELETE CASCADE,
  response TEXT NOT NULL DEFAULT 'yes',
  note TEXT,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (event_id, user_id)
);

CREATE TABLE pickup_person (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  child_id INTEGER NOT NULL REFERENCES child(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  relationship TEXT NOT NULL,
  phone TEXT,
  id_number TEXT,
  is_authorised INTEGER NOT NULL DEFAULT 1,
  expires_on TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE absence_notice (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  child_id INTEGER NOT NULL REFERENCES child(id) ON DELETE CASCADE,
  day TEXT NOT NULL,
  reason TEXT NOT NULL,
  submitted_by INTEGER REFERENCES user(id),
  status TEXT NOT NULL DEFAULT 'submitted',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE incident (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  child_id INTEGER NOT NULL REFERENCES child(id) ON DELETE CASCADE,
  reported_by INTEGER REFERENCES user(id),
  day TEXT NOT NULL,
  incident_type TEXT NOT NULL,
  severity TEXT NOT NULL DEFAULT 'minor',
  description TEXT NOT NULL,
  action_taken TEXT,
  status TEXT NOT NULL DEFAULT 'open',
  guardian_ack_at TEXT,
  manager_review_at TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE health_session (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  child_id INTEGER NOT NULL REFERENCES child(id) ON DELETE CASCADE,
  day TEXT NOT NULL,
  session_type TEXT NOT NULL DEFAULT 'illness' CHECK (session_type IN ('illness','allergy','injury','medication','check')),
  title TEXT NOT NULL,
  symptoms TEXT,
  severity TEXT NOT NULL DEFAULT 'mild' CHECK (severity IN ('mild','moderate','severe')),
  temperature TEXT,
  action_taken TEXT,
  medication TEXT,
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','monitoring','resolved')),
  guardian_notified INTEGER NOT NULL DEFAULT 0,
  recorded_by INTEGER REFERENCES user(id),
  resolved_at TEXT,
  resolution TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE consent (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  child_id INTEGER NOT NULL REFERENCES child(id) ON DELETE CASCADE,
  consent_type TEXT NOT NULL,
  granted INTEGER NOT NULL DEFAULT 0,
  granted_by INTEGER REFERENCES user(id),
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(child_id, consent_type)
);

CREATE TABLE game (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  centre_id INTEGER REFERENCES centre(id) ON DELETE CASCADE,
  code TEXT NOT NULL UNIQUE,
  title TEXT NOT NULL,
  category TEXT NOT NULL,
  age_min INTEGER NOT NULL,
  age_max INTEGER NOT NULL,
  objective TEXT NOT NULL,
  mechanics TEXT NOT NULL,
  content_fields TEXT NOT NULL,
  template TEXT NOT NULL,
  emoji TEXT NOT NULL DEFAULT '🎮',
  colour TEXT NOT NULL DEFAULT 'purple',
  status TEXT NOT NULL DEFAULT 'published',
  payload TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE game_assignment (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  game_id INTEGER NOT NULL REFERENCES game(id) ON DELETE CASCADE,
  classroom_id INTEGER REFERENCES classroom(id),
  child_id INTEGER REFERENCES child(id) ON DELETE CASCADE,
  module_id INTEGER REFERENCES module(id),
  difficulty TEXT NOT NULL DEFAULT 'standard',
  due_at TEXT,
  assigned_by INTEGER REFERENCES user(id),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE game_session (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  child_id INTEGER NOT NULL REFERENCES child(id) ON DELETE CASCADE,
  game_id INTEGER NOT NULL REFERENCES game(id),
  assignment_id INTEGER REFERENCES game_assignment(id),
  started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  completed_at TEXT,
  score INTEGER NOT NULL DEFAULT 0,
  total INTEGER NOT NULL DEFAULT 0,
  support_level TEXT NOT NULL DEFAULT 'independent'
);

CREATE TABLE game_attempt (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id INTEGER NOT NULL REFERENCES game_session(id) ON DELETE CASCADE,
  item_id TEXT,
  outcome TEXT NOT NULL,
  hint_used INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE audit_event (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tenant_id INTEGER,
  actor_id INTEGER,
  action TEXT NOT NULL,
  entity TEXT,
  entity_id INTEGER,
  detail TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_child_centre ON child(centre_id);
CREATE INDEX idx_attendance_day ON attendance(day);
CREATE INDEX idx_health_child_day ON health_session(child_id, day);
CREATE INDEX idx_health_status ON health_session(status);
CREATE INDEX idx_lesson_media_module ON lesson_media(module_id);
CREATE INDEX idx_ai_generation_module ON ai_generation(module_id);
CREATE INDEX idx_game_centre ON game(centre_id);
CREATE INDEX idx_observation_child ON observation(child_id);
CREATE INDEX idx_invoice_child ON invoice(child_id);
CREATE INDEX idx_message_thread ON message(thread_id);
