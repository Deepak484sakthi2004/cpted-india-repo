-- =============================================================
-- E-Learning Platform — Sample Seed Data
-- =============================================================
-- Run with:
--   psql $DATABASE_URL -f scripts/seed.sql
-- Or:
--   psql -U deepaksakthi -d elearning -f scripts/seed.sql
-- =============================================================

-- Clean slate (order matters due to FK constraints)
TRUNCATE TABLE
    user_lesson_progress,
    user_course_progress,
    purchases,
    payments,
    lessons,
    course_sections,
    courses,
    users
RESTART IDENTITY CASCADE;

-- =============================================================
-- USERS
-- password for all users is: Password1
-- bcrypt hash of "Password1" with 12 rounds
-- =============================================================
INSERT INTO users (id, email, full_name, hashed_password, role, is_active, signup_allowed, created_at, updated_at) VALUES

-- Admin
(
    'a0000000-0000-0000-0000-000000000001',
    'admin@elearn.com',
    'Admin User',
    '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewdBPj4oMgdgMtXi',
    'admin',
    true,
    false,
    NOW() - INTERVAL '90 days',
    NOW() - INTERVAL '90 days'
),

-- Students (have purchased courses)
(
    'b0000000-0000-0000-0000-000000000001',
    'alice@example.com',
    'Alice Johnson',
    '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewdBPj4oMgdgMtXi',
    'student',
    true,
    false,
    NOW() - INTERVAL '30 days',
    NOW() - INTERVAL '30 days'
),
(
    'b0000000-0000-0000-0000-000000000002',
    'bob@example.com',
    'Bob Williams',
    '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewdBPj4oMgdgMtXi',
    'student',
    true,
    false,
    NOW() - INTERVAL '20 days',
    NOW() - INTERVAL '20 days'
),
(
    'b0000000-0000-0000-0000-000000000003',
    'carol@example.com',
    'Carol Martinez',
    '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewdBPj4oMgdgMtXi',
    'student',
    true,
    false,
    NOW() - INTERVAL '10 days',
    NOW() - INTERVAL '10 days'
),

-- Stub user (paid but hasn't completed signup yet)
(
    'b0000000-0000-0000-0000-000000000004',
    'pending@example.com',
    '',
    NULL,
    'student',
    true,
    true,   -- signup_allowed = true (webhook ran, signup pending)
    NOW() - INTERVAL '1 day',
    NOW() - INTERVAL '1 day'
);


-- =============================================================
-- COURSES
-- =============================================================
INSERT INTO courses (id, title, slug, description, short_description, thumbnail_url, price, currency, is_published, instructor_name, total_duration_minutes, created_at, updated_at) VALUES

(
    'c0000000-0000-0000-0000-000000000001',
    'Python for Beginners',
    'python-beginners',
    'A complete beginner''s guide to Python programming. You will learn variables, control flow, functions, modules, file I/O, and object-oriented programming with hands-on projects.',
    'Learn Python from scratch with hands-on projects',
    'https://placehold.co/800x450?text=Python+Beginners',
    999.00,
    'INR',
    true,
    'Dr. Priya Sharma',
    720,
    NOW() - INTERVAL '60 days',
    NOW() - INTERVAL '60 days'
),

(
    'c0000000-0000-0000-0000-000000000002',
    'FastAPI — Build Production APIs',
    'fastapi-production',
    'Deep dive into FastAPI. Covers async endpoints, dependency injection, SQLAlchemy, Alembic migrations, JWT auth, testing, and deploying to production with Docker and Nginx.',
    'Build and deploy production-grade REST APIs with FastAPI',
    'https://placehold.co/800x450?text=FastAPI+Production',
    1499.00,
    'INR',
    true,
    'Raj Patel',
    960,
    NOW() - INTERVAL '45 days',
    NOW() - INTERVAL '45 days'
),

(
    'c0000000-0000-0000-0000-000000000003',
    'React + TypeScript Masterclass',
    'react-typescript',
    'Master modern React with TypeScript. Hooks, Context, Redux Toolkit, React Query, testing with Vitest, and deploying to Vercel.',
    'Modern React with TypeScript, hooks, and testing',
    'https://placehold.co/800x450?text=React+TypeScript',
    1299.00,
    'INR',
    true,
    'Anita Rao',
    840,
    NOW() - INTERVAL '30 days',
    NOW() - INTERVAL '30 days'
),

-- Unpublished (draft — should NOT appear in public listing)
(
    'c0000000-0000-0000-0000-000000000004',
    'PostgreSQL Advanced',
    'postgresql-advanced',
    'Advanced PostgreSQL — query optimization, indexing strategies, partitioning, replication.',
    'Advanced PostgreSQL for backend engineers',
    NULL,
    1999.00,
    'INR',
    false,   -- not published yet
    'Deepak Kumar',
    600,
    NOW() - INTERVAL '5 days',
    NOW() - INTERVAL '5 days'
);


-- =============================================================
-- COURSE SECTIONS — Python for Beginners
-- =============================================================
INSERT INTO course_sections (id, course_id, title, description, "order", created_at) VALUES
('s1000000-0000-0000-0000-000000000001', 'c0000000-0000-0000-0000-000000000001', 'Getting Started',         'Setup and your first program',         1, NOW()),
('s1000000-0000-0000-0000-000000000002', 'c0000000-0000-0000-0000-000000000001', 'Core Python Concepts',    'Variables, types, and control flow',   2, NOW()),
('s1000000-0000-0000-0000-000000000003', 'c0000000-0000-0000-0000-000000000001', 'Functions & Modules',     'Writing reusable code',                3, NOW()),
('s1000000-0000-0000-0000-000000000004', 'c0000000-0000-0000-0000-000000000001', 'Object-Oriented Python',  'Classes, inheritance, and more',       4, NOW());

-- COURSE SECTIONS — FastAPI Production
INSERT INTO course_sections (id, course_id, title, description, "order", created_at) VALUES
('s2000000-0000-0000-0000-000000000001', 'c0000000-0000-0000-0000-000000000002', 'FastAPI Fundamentals',    'Routing, request/response, validation', 1, NOW()),
('s2000000-0000-0000-0000-000000000002', 'c0000000-0000-0000-0000-000000000002', 'Database Integration',    'SQLAlchemy async + Alembic',           2, NOW()),
('s2000000-0000-0000-0000-000000000003', 'c0000000-0000-0000-0000-000000000002', 'Auth & Security',         'JWT, OAuth2, role-based access',       3, NOW()),
('s2000000-0000-0000-0000-000000000004', 'c0000000-0000-0000-0000-000000000002', 'Testing & Deployment',    'Pytest, Docker, Nginx, CI/CD',         4, NOW());

-- COURSE SECTIONS — React TypeScript
INSERT INTO course_sections (id, course_id, title, description, "order", created_at) VALUES
('s3000000-0000-0000-0000-000000000001', 'c0000000-0000-0000-0000-000000000003', 'TypeScript Essentials',   'Types, interfaces, generics',          1, NOW()),
('s3000000-0000-0000-0000-000000000002', 'c0000000-0000-0000-0000-000000000003', 'React Hooks Deep Dive',   'useState, useEffect, custom hooks',    2, NOW()),
('s3000000-0000-0000-0000-000000000003', 'c0000000-0000-0000-0000-000000000003', 'State Management',        'Context API and Redux Toolkit',        3, NOW());


-- =============================================================
-- LESSONS — Python for Beginners > Getting Started (4 lessons)
-- =============================================================
INSERT INTO lessons (id, section_id, title, description, lesson_type, content_url, duration_minutes, "order", is_preview, created_at) VALUES
(
    'l1100000-0000-0000-0000-000000000001',
    's1000000-0000-0000-0000-000000000001',
    'Welcome & Course Overview',
    'What you will learn and how to get the most out of this course',
    'video',
    'https://storage.example.com/python-beginners/s1/l1-welcome.mp4',
    8, 1, true, NOW()   -- is_preview = true (free)
),
(
    'l1100000-0000-0000-0000-000000000002',
    's1000000-0000-0000-0000-000000000001',
    'Installing Python & VS Code',
    'Install Python 3.11 and set up VS Code with extensions',
    'video',
    'https://storage.example.com/python-beginners/s1/l2-install.mp4',
    15, 2, true, NOW()  -- is_preview = true (free)
),
(
    'l1100000-0000-0000-0000-000000000003',
    's1000000-0000-0000-0000-000000000001',
    'Hello World & the Python REPL',
    'Running your first Python script and exploring the interactive shell',
    'video',
    'https://storage.example.com/python-beginners/s1/l3-hello.mp4',
    12, 3, false, NOW()
),
(
    'l1100000-0000-0000-0000-000000000004',
    's1000000-0000-0000-0000-000000000001',
    'Setup Quiz',
    'Check your understanding of the setup process',
    'quiz',
    NULL,
    5, 4, false, NOW()
);

-- LESSONS — Python > Core Python Concepts (5 lessons)
INSERT INTO lessons (id, section_id, title, description, lesson_type, content_url, duration_minutes, "order", is_preview, created_at) VALUES
('l1200000-0000-0000-0000-000000000001', 's1000000-0000-0000-0000-000000000002', 'Variables & Data Types',     'int, float, str, bool, None',                      'video', 'https://storage.example.com/python-beginners/s2/l1.mp4', 20, 1, false, NOW()),
('l1200000-0000-0000-0000-000000000002', 's1000000-0000-0000-0000-000000000002', 'Lists, Tuples & Dicts',       'Working with Python collections',                  'video', 'https://storage.example.com/python-beginners/s2/l2.mp4', 25, 2, false, NOW()),
('l1200000-0000-0000-0000-000000000003', 's1000000-0000-0000-0000-000000000002', 'If / Elif / Else',            'Conditional logic and comparison operators',       'video', 'https://storage.example.com/python-beginners/s2/l3.mp4', 18, 3, false, NOW()),
('l1200000-0000-0000-0000-000000000004', 's1000000-0000-0000-0000-000000000002', 'For & While Loops',           'Iteration patterns in Python',                     'video', 'https://storage.example.com/python-beginners/s2/l4.mp4', 22, 4, false, NOW()),
('l1200000-0000-0000-0000-000000000005', 's1000000-0000-0000-0000-000000000002', 'Core Concepts Quiz',          'Test your knowledge',                              'quiz',  NULL,                                                     10, 5, false, NOW());

-- LESSONS — Python > Functions & Modules (4 lessons)
INSERT INTO lessons (id, section_id, title, description, lesson_type, content_url, duration_minutes, "order", is_preview, created_at) VALUES
('l1300000-0000-0000-0000-000000000001', 's1000000-0000-0000-0000-000000000003', 'Defining Functions',          'def, parameters, return values, scope',            'video', 'https://storage.example.com/python-beginners/s3/l1.mp4', 20, 1, false, NOW()),
('l1300000-0000-0000-0000-000000000002', 's1000000-0000-0000-0000-000000000003', 'args, kwargs & Defaults',     'Flexible function signatures',                     'video', 'https://storage.example.com/python-beginners/s3/l2.mp4', 18, 2, false, NOW()),
('l1300000-0000-0000-0000-000000000003', 's1000000-0000-0000-0000-000000000003', 'Importing Modules',           'The standard library and pip packages',            'video', 'https://storage.example.com/python-beginners/s3/l3.mp4', 15, 3, false, NOW()),
('l1300000-0000-0000-0000-000000000004', 's1000000-0000-0000-0000-000000000003', 'Building a CLI App',          'Put it all together — a real command-line tool',   'video', 'https://storage.example.com/python-beginners/s3/l4.mp4', 30, 4, false, NOW());

-- LESSONS — Python > OOP (4 lessons)
INSERT INTO lessons (id, section_id, title, description, lesson_type, content_url, duration_minutes, "order", is_preview, created_at) VALUES
('l1400000-0000-0000-0000-000000000001', 's1000000-0000-0000-0000-000000000004', 'Classes & Objects',           'Defining classes, __init__, self',                 'video', 'https://storage.example.com/python-beginners/s4/l1.mp4', 25, 1, false, NOW()),
('l1400000-0000-0000-0000-000000000002', 's1000000-0000-0000-0000-000000000004', 'Inheritance & Polymorphism',  'Extending classes and overriding methods',         'video', 'https://storage.example.com/python-beginners/s4/l2.mp4', 28, 2, false, NOW()),
('l1400000-0000-0000-0000-000000000003', 's1000000-0000-0000-0000-000000000004', 'Dunder Methods',              '__str__, __repr__, __len__ and friends',            'video', 'https://storage.example.com/python-beginners/s4/l3.mp4', 20, 3, false, NOW()),
('l1400000-0000-0000-0000-000000000004', 's1000000-0000-0000-0000-000000000004', 'Final Project',               'Build a bank account system using OOP',            'video', 'https://storage.example.com/python-beginners/s4/l4.mp4', 45, 4, false, NOW());

-- LESSONS — FastAPI > Fundamentals (4 lessons)
INSERT INTO lessons (id, section_id, title, description, lesson_type, content_url, duration_minutes, "order", is_preview, created_at) VALUES
('l2100000-0000-0000-0000-000000000001', 's2000000-0000-0000-0000-000000000001', 'What is FastAPI?',            'Async Python, ASGI, and why FastAPI',              'video', 'https://storage.example.com/fastapi/s1/l1.mp4', 12, 1, true,  NOW()),
('l2100000-0000-0000-0000-000000000002', 's2000000-0000-0000-0000-000000000001', 'Path & Query Params',         'Routing, path params, query strings',              'video', 'https://storage.example.com/fastapi/s1/l2.mp4', 18, 2, false, NOW()),
('l2100000-0000-0000-0000-000000000003', 's2000000-0000-0000-0000-000000000001', 'Pydantic Models',             'Request/response validation with Pydantic v2',    'video', 'https://storage.example.com/fastapi/s1/l3.mp4', 22, 3, false, NOW()),
('l2100000-0000-0000-0000-000000000004', 's2000000-0000-0000-0000-000000000001', 'Dependency Injection',        'Depends(), lifespan, and middleware',              'video', 'https://storage.example.com/fastapi/s1/l4.mp4', 25, 4, false, NOW());

-- LESSONS — FastAPI > Database (4 lessons)
INSERT INTO lessons (id, section_id, title, description, lesson_type, content_url, duration_minutes, "order", is_preview, created_at) VALUES
('l2200000-0000-0000-0000-000000000001', 's2000000-0000-0000-0000-000000000002', 'Async SQLAlchemy Setup',      'Engine, session factory, get_db()',                'video', 'https://storage.example.com/fastapi/s2/l1.mp4', 20, 1, false, NOW()),
('l2200000-0000-0000-0000-000000000002', 's2000000-0000-0000-0000-000000000002', 'ORM Models & Relationships',  'Mapped columns, FK, one-to-many',                  'video', 'https://storage.example.com/fastapi/s2/l2.mp4', 25, 2, false, NOW()),
('l2200000-0000-0000-0000-000000000003', 's2000000-0000-0000-0000-000000000002', 'Alembic Migrations',          'autogenerate, upgrade, downgrade',                 'video', 'https://storage.example.com/fastapi/s2/l3.mp4', 20, 3, false, NOW()),
('l2200000-0000-0000-0000-000000000004', 's2000000-0000-0000-0000-000000000002', 'Repository Pattern',          'Separating DB logic from business logic',          'video', 'https://storage.example.com/fastapi/s2/l4.mp4', 22, 4, false, NOW());

-- LESSONS — FastAPI > Auth (3 lessons)
INSERT INTO lessons (id, section_id, title, description, lesson_type, content_url, duration_minutes, "order", is_preview, created_at) VALUES
('l2300000-0000-0000-0000-000000000001', 's2000000-0000-0000-0000-000000000003', 'JWT Access & Refresh Tokens', 'Creating, signing, and validating JWTs',           'video', 'https://storage.example.com/fastapi/s3/l1.mp4', 25, 1, false, NOW()),
('l2300000-0000-0000-0000-000000000002', 's2000000-0000-0000-0000-000000000003', 'Protected Routes',            'get_current_user dependency',                      'video', 'https://storage.example.com/fastapi/s3/l2.mp4', 18, 2, false, NOW()),
('l2300000-0000-0000-0000-000000000003', 's2000000-0000-0000-0000-000000000003', 'Role-Based Access Control',   'Admin vs student authorization',                   'video', 'https://storage.example.com/fastapi/s3/l3.mp4', 20, 3, false, NOW());

-- LESSONS — FastAPI > Testing & Deployment (3 lessons)
INSERT INTO lessons (id, section_id, title, description, lesson_type, content_url, duration_minutes, "order", is_preview, created_at) VALUES
('l2400000-0000-0000-0000-000000000001', 's2000000-0000-0000-0000-000000000004', 'Async Testing with Pytest',   'TestClient, fixtures, DB override',                'video', 'https://storage.example.com/fastapi/s4/l1.mp4', 28, 1, false, NOW()),
('l2400000-0000-0000-0000-000000000002', 's2000000-0000-0000-0000-000000000004', 'Docker & Docker Compose',     'Containerising FastAPI + PostgreSQL',              'video', 'https://storage.example.com/fastapi/s4/l2.mp4', 30, 2, false, NOW()),
('l2400000-0000-0000-0000-000000000003', 's2000000-0000-0000-0000-000000000004', 'Nginx + Gunicorn + SSL',      'Production deployment on a Linux VPS',             'video', 'https://storage.example.com/fastapi/s4/l3.mp4', 35, 3, false, NOW());

-- LESSONS — React TypeScript > TypeScript Essentials (3 lessons)
INSERT INTO lessons (id, section_id, title, description, lesson_type, content_url, duration_minutes, "order", is_preview, created_at) VALUES
('l3100000-0000-0000-0000-000000000001', 's3000000-0000-0000-0000-000000000001', 'Types & Interfaces',          'Primitive types, interfaces vs types',             'video', 'https://storage.example.com/react-ts/s1/l1.mp4', 18, 1, true,  NOW()),
('l3100000-0000-0000-0000-000000000002', 's3000000-0000-0000-0000-000000000001', 'Generics',                    'Writing reusable typed functions and components',  'video', 'https://storage.example.com/react-ts/s1/l2.mp4', 22, 2, false, NOW()),
('l3100000-0000-0000-0000-000000000003', 's3000000-0000-0000-0000-000000000001', 'Typing React Props',          'FC, PropsWithChildren, event types',               'video', 'https://storage.example.com/react-ts/s1/l3.mp4', 20, 3, false, NOW());

-- LESSONS — React TypeScript > Hooks (3 lessons)
INSERT INTO lessons (id, section_id, title, description, lesson_type, content_url, duration_minutes, "order", is_preview, created_at) VALUES
('l3200000-0000-0000-0000-000000000001', 's3000000-0000-0000-0000-000000000002', 'useState & useEffect',        'Managing state and side effects',                  'video', 'https://storage.example.com/react-ts/s2/l1.mp4', 25, 1, false, NOW()),
('l3200000-0000-0000-0000-000000000002', 's3000000-0000-0000-0000-000000000002', 'useRef & useCallback',        'Refs, memoisation, and performance',               'video', 'https://storage.example.com/react-ts/s2/l2.mp4', 20, 2, false, NOW()),
('l3200000-0000-0000-0000-000000000003', 's3000000-0000-0000-0000-000000000002', 'Custom Hooks',                'Extracting logic into reusable hooks',             'video', 'https://storage.example.com/react-ts/s2/l3.mp4', 22, 3, false, NOW());

-- LESSONS — React TypeScript > State Management (3 lessons)
INSERT INTO lessons (id, section_id, title, description, lesson_type, content_url, duration_minutes, "order", is_preview, created_at) VALUES
('l3300000-0000-0000-0000-000000000001', 's3000000-0000-0000-0000-000000000003', 'Context API',                 'createContext, useContext, Provider pattern',       'video', 'https://storage.example.com/react-ts/s3/l1.mp4', 20, 1, false, NOW()),
('l3300000-0000-0000-0000-000000000002', 's3000000-0000-0000-0000-000000000003', 'Redux Toolkit',               'createSlice, configureStore, useSelector',         'video', 'https://storage.example.com/react-ts/s3/l2.mp4', 30, 2, false, NOW()),
('l3300000-0000-0000-0000-000000000003', 's3000000-0000-0000-0000-000000000003', 'React Query',                 'Server state, caching, mutations',                 'video', 'https://storage.example.com/react-ts/s3/l3.mp4', 28, 3, false, NOW());


-- =============================================================
-- PAYMENTS
-- =============================================================
INSERT INTO payments (id, user_email, course_id, gateway, gateway_order_id, gateway_payment_id, amount, currency, status, created_at, updated_at) VALUES

-- Alice paid for Python course (success)
(
    'p0000000-0000-0000-0000-000000000001',
    'alice@example.com',
    'c0000000-0000-0000-0000-000000000001',
    'razorpay',
    'order_AlicePython001',
    'pay_AlicePython001',
    99900,   -- 999.00 INR in paise
    'INR',
    'success',
    NOW() - INTERVAL '30 days',
    NOW() - INTERVAL '30 days'
),

-- Alice paid for FastAPI course (success)
(
    'p0000000-0000-0000-0000-000000000002',
    'alice@example.com',
    'c0000000-0000-0000-0000-000000000002',
    'razorpay',
    'order_AliceFastAPI001',
    'pay_AliceFastAPI001',
    149900,
    'INR',
    'success',
    NOW() - INTERVAL '25 days',
    NOW() - INTERVAL '25 days'
),

-- Bob paid for FastAPI course (success)
(
    'p0000000-0000-0000-0000-000000000003',
    'bob@example.com',
    'c0000000-0000-0000-0000-000000000002',
    'razorpay',
    'order_BobFastAPI001',
    'pay_BobFastAPI001',
    149900,
    'INR',
    'success',
    NOW() - INTERVAL '20 days',
    NOW() - INTERVAL '20 days'
),

-- Carol paid for React course (success)
(
    'p0000000-0000-0000-0000-000000000004',
    'carol@example.com',
    'c0000000-0000-0000-0000-000000000003',
    'razorpay',
    'order_CarolReact001',
    'pay_CarolReact001',
    129900,
    'INR',
    'success',
    NOW() - INTERVAL '10 days',
    NOW() - INTERVAL '10 days'
),

-- Pending user paid for Python course — webhook fired, signup pending
(
    'p0000000-0000-0000-0000-000000000005',
    'pending@example.com',
    'c0000000-0000-0000-0000-000000000001',
    'razorpay',
    'order_PendingPython001',
    'pay_PendingPython001',
    99900,
    'INR',
    'success',
    NOW() - INTERVAL '1 day',
    NOW() - INTERVAL '1 day'
),

-- A failed payment (no purchase created)
(
    'p0000000-0000-0000-0000-000000000006',
    'bob@example.com',
    'c0000000-0000-0000-0000-000000000003',
    'razorpay',
    'order_BobReactFailed01',
    NULL,    -- no payment ID — payment never completed
    129900,
    'INR',
    'failed',
    NOW() - INTERVAL '18 days',
    NOW() - INTERVAL '18 days'
);


-- =============================================================
-- PURCHASES
-- (only created after payment.status = 'success')
-- =============================================================
INSERT INTO purchases (id, user_id, course_id, amount_paid, currency, purchased_at) VALUES

-- Alice → Python
(
    'pu000000-0000-0000-0000-000000000001',
    'b0000000-0000-0000-0000-000000000001',
    'c0000000-0000-0000-0000-000000000001',
    999.00, 'INR',
    NOW() - INTERVAL '30 days'
),

-- Alice → FastAPI
(
    'pu000000-0000-0000-0000-000000000002',
    'b0000000-0000-0000-0000-000000000001',
    'c0000000-0000-0000-0000-000000000002',
    1499.00, 'INR',
    NOW() - INTERVAL '25 days'
),

-- Bob → FastAPI
(
    'pu000000-0000-0000-0000-000000000003',
    'b0000000-0000-0000-0000-000000000002',
    'c0000000-0000-0000-0000-000000000002',
    1499.00, 'INR',
    NOW() - INTERVAL '20 days'
),

-- Carol → React
(
    'pu000000-0000-0000-0000-000000000004',
    'b0000000-0000-0000-0000-000000000003',
    'c0000000-0000-0000-0000-000000000003',
    1299.00, 'INR',
    NOW() - INTERVAL '10 days'
),

-- Pending user → Python (purchase created by webhook)
(
    'pu000000-0000-0000-0000-000000000005',
    'b0000000-0000-0000-0000-000000000004',
    'c0000000-0000-0000-0000-000000000001',
    999.00, 'INR',
    NOW() - INTERVAL '1 day'
);


-- =============================================================
-- USER COURSE PROGRESS
-- total_lessons matches the lessons inserted above
-- Python = 17 lessons, FastAPI = 14 lessons, React = 9 lessons
-- =============================================================
INSERT INTO user_course_progress (user_id, course_id, total_lessons, completed_lessons, completion_pct, last_accessed_at, completed_at) VALUES

-- Alice on Python — 100% complete
(
    'b0000000-0000-0000-0000-000000000001',
    'c0000000-0000-0000-0000-000000000001',
    17, 17, 100.00,
    NOW() - INTERVAL '5 days',
    NOW() - INTERVAL '5 days'    -- completed_at set
),

-- Alice on FastAPI — 50% (7 of 14)
(
    'b0000000-0000-0000-0000-000000000001',
    'c0000000-0000-0000-0000-000000000002',
    14, 7, 50.00,
    NOW() - INTERVAL '2 days',
    NULL
),

-- Bob on FastAPI — just started (2 of 14)
(
    'b0000000-0000-0000-0000-000000000002',
    'c0000000-0000-0000-0000-000000000002',
    14, 2, 14.29,
    NOW() - INTERVAL '1 day',
    NULL
),

-- Carol on React — 33% (3 of 9)
(
    'b0000000-0000-0000-0000-000000000003',
    'c0000000-0000-0000-0000-000000000003',
    9, 3, 33.33,
    NOW() - INTERVAL '3 days',
    NULL
),

-- Pending user — progress initialized, 0% (hasn't logged in yet)
(
    'b0000000-0000-0000-0000-000000000004',
    'c0000000-0000-0000-0000-000000000001',
    17, 0, 0.00,
    NULL,
    NULL
);


-- =============================================================
-- USER LESSON PROGRESS
-- =============================================================

-- Alice completed all Python lessons (17/17)
INSERT INTO user_lesson_progress (user_id, lesson_id, course_id, is_completed, completed_at, watch_time_seconds) VALUES
('b0000000-0000-0000-0000-000000000001', 'l1100000-0000-0000-0000-000000000001', 'c0000000-0000-0000-0000-000000000001', true, NOW() - INTERVAL '28 days', 480),
('b0000000-0000-0000-0000-000000000001', 'l1100000-0000-0000-0000-000000000002', 'c0000000-0000-0000-0000-000000000001', true, NOW() - INTERVAL '28 days', 900),
('b0000000-0000-0000-0000-000000000001', 'l1100000-0000-0000-0000-000000000003', 'c0000000-0000-0000-0000-000000000001', true, NOW() - INTERVAL '27 days', 720),
('b0000000-0000-0000-0000-000000000001', 'l1100000-0000-0000-0000-000000000004', 'c0000000-0000-0000-0000-000000000001', true, NOW() - INTERVAL '27 days', 300),
('b0000000-0000-0000-0000-000000000001', 'l1200000-0000-0000-0000-000000000001', 'c0000000-0000-0000-0000-000000000001', true, NOW() - INTERVAL '26 days', 1200),
('b0000000-0000-0000-0000-000000000001', 'l1200000-0000-0000-0000-000000000002', 'c0000000-0000-0000-0000-000000000001', true, NOW() - INTERVAL '26 days', 1500),
('b0000000-0000-0000-0000-000000000001', 'l1200000-0000-0000-0000-000000000003', 'c0000000-0000-0000-0000-000000000001', true, NOW() - INTERVAL '25 days', 1080),
('b0000000-0000-0000-0000-000000000001', 'l1200000-0000-0000-0000-000000000004', 'c0000000-0000-0000-0000-000000000001', true, NOW() - INTERVAL '25 days', 1320),
('b0000000-0000-0000-0000-000000000001', 'l1200000-0000-0000-0000-000000000005', 'c0000000-0000-0000-0000-000000000001', true, NOW() - INTERVAL '24 days', 600),
('b0000000-0000-0000-0000-000000000001', 'l1300000-0000-0000-0000-000000000001', 'c0000000-0000-0000-0000-000000000001', true, NOW() - INTERVAL '20 days', 1200),
('b0000000-0000-0000-0000-000000000001', 'l1300000-0000-0000-0000-000000000002', 'c0000000-0000-0000-0000-000000000001', true, NOW() - INTERVAL '20 days', 1080),
('b0000000-0000-0000-0000-000000000001', 'l1300000-0000-0000-0000-000000000003', 'c0000000-0000-0000-0000-000000000001', true, NOW() - INTERVAL '15 days', 900),
('b0000000-0000-0000-0000-000000000001', 'l1300000-0000-0000-0000-000000000004', 'c0000000-0000-0000-0000-000000000001', true, NOW() - INTERVAL '12 days', 1800),
('b0000000-0000-0000-0000-000000000001', 'l1400000-0000-0000-0000-000000000001', 'c0000000-0000-0000-0000-000000000001', true, NOW() - INTERVAL '10 days', 1500),
('b0000000-0000-0000-0000-000000000001', 'l1400000-0000-0000-0000-000000000002', 'c0000000-0000-0000-0000-000000000001', true, NOW() - INTERVAL '8 days',  1680),
('b0000000-0000-0000-0000-000000000001', 'l1400000-0000-0000-0000-000000000003', 'c0000000-0000-0000-0000-000000000001', true, NOW() - INTERVAL '7 days',  1200),
('b0000000-0000-0000-0000-000000000001', 'l1400000-0000-0000-0000-000000000004', 'c0000000-0000-0000-0000-000000000001', true, NOW() - INTERVAL '5 days',  2700);

-- Alice on FastAPI — first 7 lessons complete (sections 1 and 2)
INSERT INTO user_lesson_progress (user_id, lesson_id, course_id, is_completed, completed_at, watch_time_seconds) VALUES
('b0000000-0000-0000-0000-000000000001', 'l2100000-0000-0000-0000-000000000001', 'c0000000-0000-0000-0000-000000000002', true, NOW() - INTERVAL '23 days', 720),
('b0000000-0000-0000-0000-000000000001', 'l2100000-0000-0000-0000-000000000002', 'c0000000-0000-0000-0000-000000000002', true, NOW() - INTERVAL '22 days', 1080),
('b0000000-0000-0000-0000-000000000001', 'l2100000-0000-0000-0000-000000000003', 'c0000000-0000-0000-0000-000000000002', true, NOW() - INTERVAL '21 days', 1320),
('b0000000-0000-0000-0000-000000000001', 'l2100000-0000-0000-0000-000000000004', 'c0000000-0000-0000-0000-000000000002', true, NOW() - INTERVAL '20 days', 1500),
('b0000000-0000-0000-0000-000000000001', 'l2200000-0000-0000-0000-000000000001', 'c0000000-0000-0000-0000-000000000002', true, NOW() - INTERVAL '10 days', 1200),
('b0000000-0000-0000-0000-000000000001', 'l2200000-0000-0000-0000-000000000002', 'c0000000-0000-0000-0000-000000000002', true, NOW() - INTERVAL '4 days',  1500),
('b0000000-0000-0000-0000-000000000001', 'l2200000-0000-0000-0000-000000000003', 'c0000000-0000-0000-0000-000000000002', true, NOW() - INTERVAL '2 days',  1200);

-- Bob on FastAPI — first 2 lessons
INSERT INTO user_lesson_progress (user_id, lesson_id, course_id, is_completed, completed_at, watch_time_seconds) VALUES
('b0000000-0000-0000-0000-000000000002', 'l2100000-0000-0000-0000-000000000001', 'c0000000-0000-0000-0000-000000000002', true, NOW() - INTERVAL '19 days', 720),
('b0000000-0000-0000-0000-000000000002', 'l2100000-0000-0000-0000-000000000002', 'c0000000-0000-0000-0000-000000000002', true, NOW() - INTERVAL '18 days', 1080);

-- Carol on React — first 3 lessons of section 1
INSERT INTO user_lesson_progress (user_id, lesson_id, course_id, is_completed, completed_at, watch_time_seconds) VALUES
('b0000000-0000-0000-0000-000000000003', 'l3100000-0000-0000-0000-000000000001', 'c0000000-0000-0000-0000-000000000003', true, NOW() - INTERVAL '9 days', 1080),
('b0000000-0000-0000-0000-000000000003', 'l3100000-0000-0000-0000-000000000002', 'c0000000-0000-0000-0000-000000000003', true, NOW() - INTERVAL '8 days', 1320),
('b0000000-0000-0000-0000-000000000003', 'l3100000-0000-0000-0000-000000000003', 'c0000000-0000-0000-0000-000000000003', true, NOW() - INTERVAL '7 days', 1200);


-- =============================================================
-- VERIFY (run these SELECTs to confirm data looks right)
-- =============================================================
SELECT '--- Users ---' AS "";
SELECT id, email, role, is_active, signup_allowed FROM users;

SELECT '--- Courses ---' AS "";
SELECT id, title, slug, price, is_published FROM courses;

SELECT '--- Lesson counts per course ---' AS "";
SELECT c.title, COUNT(l.id) AS lesson_count
FROM courses c
JOIN course_sections cs ON cs.course_id = c.id
JOIN lessons l ON l.section_id = cs.id
GROUP BY c.title ORDER BY c.title;

SELECT '--- Purchases ---' AS "";
SELECT u.email, c.title, p.amount_paid, p.purchased_at
FROM purchases p
JOIN users u ON u.id = p.user_id
JOIN courses c ON c.id = p.course_id
ORDER BY p.purchased_at;

SELECT '--- Course progress summary ---' AS "";
SELECT u.email, c.title, ucp.completed_lessons, ucp.total_lessons, ucp.completion_pct
FROM user_course_progress ucp
JOIN users u ON u.id = ucp.user_id
JOIN courses c ON c.id = ucp.course_id
ORDER BY u.email, c.title;