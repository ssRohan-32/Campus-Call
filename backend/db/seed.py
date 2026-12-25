"""Idempotent seed script with realistic BRAC University CampusCall demonstration data."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import bcrypt
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


def _hash_pw(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt(rounds=10)).decode("utf-8")


def seed_database(database_url: str):
    now = datetime.now(timezone.utc)

    with psycopg.connect(database_url, row_factory=dict_row, autocommit=False) as conn:
        with conn.cursor() as cur:
            # 1. Roles
            roles_data = [
                ("student", "BRAC University student who posts, accepts, completes tasks, and redeems rewards."),
                ("moderator", "CampusCall moderator overseeing task approval, completion verification, and reports."),
                ("superadmin", "Platform SuperAdmin managing users, categories, partners, rewards, points, and settings."),
            ]
            for name, desc in roles_data:
                cur.execute(
                    """
                    INSERT INTO roles (name, description) VALUES (%s, %s)
                    ON CONFLICT (name) DO NOTHING
                    """,
                    (name, desc),
                )
            cur.execute("SELECT id, name FROM roles")
            role_ids = {r["name"]: r["id"] for r in cur.fetchall()}

            # 2. Platform Settings
            settings_data = [
                ("platform_name", "CampusCall", "string", "general", "Official platform name displayed across the portal."),
                ("university_name", "BRAC University", "string", "general", "Partner university for CampusCall verification."),
                ("campus_location", "Merul Badda, Dhaka 1212", "string", "general", "Primary campus address."),
                ("min_task_points", "10", "number", "points", "Minimum reward points allowed for any task."),
                ("max_task_points", "500", "number", "points", "Maximum reward points allowed for any task."),
                ("welcome_bonus_points", "50", "number", "points", "Bonus points credited to newly registered students."),
                ("max_active_assignments_per_student", "5", "number", "tasks", "Maximum simultaneous active tasks per student."),
                ("require_task_moderation", "true", "boolean", "tasks", "Require moderator approval before tasks become open."),
                ("allow_new_registrations", "true", "boolean", "access", "Allow new BRAC University student registrations."),
                ("allow_reward_redemptions", "true", "boolean", "rewards", "Enable or pause reward redemptions platform-wide."),
                ("academic_integrity_notice", "All academic tasks must strictly support learning (tutoring, concept walkthroughs, note organization). Completing graded assessments for another student is prohibited.", "string", "tasks", "Policy banner shown during task creation."),
                ("support_email", "support@campuscall.bracu.edu", "string", "general", "Public contact email address."),
            ]
            for key, val, vtype, cat, desc in settings_data:
                cur.execute(
                    """
                    INSERT INTO platform_settings (setting_key, setting_value, value_type, category, description)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (setting_key) DO NOTHING
                    """,
                    (key, val, vtype, cat, desc),
                )

            # 3. Task Categories
            categories_data = [
                ("Peer Tutoring", "peer-tutoring", "One-on-one concept walkthroughs, exam prep guidance, and problem-solving sessions.", "graduation-cap", True, 30, 300, 1),
                ("Study Assistance", "study-assistance", "Note organization, bibliography formatting, reading group coordination, and flashcard decks.", "book-open", True, 20, 200, 2),
                ("Campus Assistance", "campus-assistance", "Campus navigation, lab queue support, book pickups from Ayesha Abed Library, and errands.", "map-pin", False, 15, 150, 3),
                ("Lost and Found", "lost-and-found", "Help recover lost ID cards, chargers, notebooks, or umbrellas across campus floors.", "search", False, 20, 120, 4),
                ("Event Assistance", "event-assistance", "Setup, registration desk support, photography, and logistics for club events and seminars.", "calendar", False, 40, 350, 5),
                ("Technical Support", "technical-support", "Linux/Python setup help, projector calibration, Git troubleshooting, and lab software installs.", "laptop", False, 30, 300, 6),
                ("Creative Assistance", "creative-assistance", "Club poster feedback, slide layout polishing, video trimming, and visual templates.", "palette", False, 35, 350, 7),
                ("Volunteer Activities", "volunteer-activities", "Community drives, blood donation camp support, campus sustainability, and accessibility help.", "heart-handshake", False, 40, 400, 8),
                ("Other", "other", "Any constructive, policy-compliant BRAC University campus task.", "clipboard-list", False, 10, 250, 9),
            ]
            for name, slug, desc, icon, is_acad, min_p, max_p, order in categories_data:
                cur.execute(
                    """
                    INSERT INTO task_categories (name, slug, description, icon, is_academic, min_points, max_points, display_order)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (slug) DO NOTHING
                    """,
                    (name, slug, desc, icon, is_acad, min_p, max_p, order),
                )
            cur.execute("SELECT id, slug FROM task_categories")
            cat_ids = {r["slug"]: r["id"] for r in cur.fetchall()}

            # 4. Seed guard for demo users / content (idempotent)
            cur.execute("SELECT COUNT(*) AS cnt FROM users WHERE email = 'admin@campuscall.bracu.ac.bd'")
            if cur.fetchone()["cnt"] > 0:
                print("[seed] Demonstration data already exists; skipping duplicate seed.")
                return

            # Users for all 3 roles
            demo_pw_admin = _hash_pw("Admin@1234")
            demo_pw_mod = _hash_pw("Mod@12345")
            demo_pw_stu = _hash_pw("Student@123")

            users_spec = [
                ("superadmin", "Dr. Mahmudul Hasan", "admin@campuscall.bracu.ac.bd", demo_pw_admin, "01711-000101", None),
                ("moderator", "Farhana Rahman", "moderator@campuscall.bracu.ac.bd", demo_pw_mod, "01711-000201", None),
                ("moderator", "Tariqul Islam", "tariq.mod@campuscall.bracu.ac.bd", demo_pw_mod, "01711-000202", None),
                ("student", "Rafiq Ahmed", "rafiq.ahmed@g.bracu.ac.bd", demo_pw_stu, "01712-334455", {
                    "sid": "22101045", "dept": "Computer Science & Engineering", "prog": "B.Sc. in CSE", "sem": "Spring 2026",
                    "bio": "CSE senior interested in distributed systems, peer tutoring for Data Structures, and robotics club logistics.",
                    "skills": ["Python", "Data Structures", "Git", "PostgreSQL"],
                    "balance": 320, "lifetime": 470, "redeemed": 150, "completed": 4, "posted": 3,
                }),
                ("student", "Nusrat Jahan", "nusrat.jahan@g.bracu.ac.bd", demo_pw_stu, "01713-556677", {
                    "sid": "22204018", "dept": "Electrical & Electronic Engineering", "prog": "B.Sc. in EEE", "sem": "Spring 2026",
                    "bio": "EEE undergrad and BRACU Debate Club organizer. Happy to help with circuit theory concepts and event setups.",
                    "skills": ["Circuit Analysis", "MATLAB", "Event Management", "LaTeX"],
                    "balance": 210, "lifetime": 290, "redeemed": 80, "completed": 3, "posted": 4,
                }),
                ("student", "Tanvir Hossain", "tanvir.hossain@g.bracu.ac.bd", demo_pw_stu, "01714-778899", {
                    "sid": "23101122", "dept": "BRAC Business School", "prog": "BBA", "sem": "Spring 2026",
                    "bio": "Finance & Analytics major assisting with slide design, Excel dashboards, and volunteer drives.",
                    "skills": ["Canva", "Excel", "Presentation Design", "Photography"],
                    "balance": 140, "lifetime": 140, "redeemed": 0, "completed": 2, "posted": 2,
                }),
                ("student", "Sadia Afrin", "sadia.afrin@g.bracu.ac.bd", demo_pw_stu, "01715-112233", {
                    "sid": "23201089", "dept": "Architecture", "prog": "B.Arch", "sem": "Spring 2026",
                    "bio": "Studio enthusiast passionate about visual storytelling, campus wayfinding, and community sustainability projects.",
                    "skills": ["Illustrator", "Figma", "3D Modeling", "Sketching"],
                    "balance": 95, "lifetime": 95, "redeemed": 0, "completed": 1, "posted": 2,
                }),
                ("student", "Mehedi Hasan", "mehedi.hasan@g.bracu.ac.bd", demo_pw_stu, "01716-445566", {
                    "sid": "21301067", "dept": "Computer Science & Engineering", "prog": "B.Sc. in CSE", "sem": "Spring 2026",
                    "bio": "Full-stack developer, Linux club volunteer, and TA alum helping juniors with debugging environments.",
                    "skills": ["Linux", "React", "Docker", "Networking"],
                    "balance": 45, "lifetime": 45, "redeemed": 0, "completed": 0, "posted": 2,
                }),
            ]

            user_ids = {}
            for role_name, full_name, email, pw_hash, phone, profile in users_spec:
                cur.execute(
                    """
                    INSERT INTO users (role_id, full_name, email, password_hash, status, phone)
                    VALUES (%s, %s, %s, %s, 'active', %s)
                    RETURNING id
                    """,
                    (role_ids[role_name], full_name, email, pw_hash, phone),
                )
                uid = cur.fetchone()["id"]
                user_ids[email] = uid
                if profile:
                    cur.execute(
                        """
                        INSERT INTO student_profiles (
                            user_id, student_id_number, department, program, semester, bio, skills,
                            points_balance, lifetime_points_earned, total_points_redeemed,
                            tasks_completed_count, tasks_posted_count, academic_integrity_agreed
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE)
                        """,
                        (
                            uid, profile["sid"], profile["dept"], profile["prog"], profile["sem"],
                            profile["bio"], profile["skills"], profile["balance"], profile["lifetime"],
                            profile["redeemed"], profile["completed"], profile["posted"],
                        ),
                    )

            admin_id = user_ids["admin@campuscall.bracu.ac.bd"]
            mod1_id = user_ids["moderator@campuscall.bracu.ac.bd"]
            mod2_id = user_ids["tariq.mod@campuscall.bracu.ac.bd"]
            rafiq_id = user_ids["rafiq.ahmed@g.bracu.ac.bd"]
            nusrat_id = user_ids["nusrat.jahan@g.bracu.ac.bd"]
            tanvir_id = user_ids["tanvir.hossain@g.bracu.ac.bd"]
            sadia_id = user_ids["sadia.afrin@g.bracu.ac.bd"]
            mehedi_id = user_ids["mehedi.hasan@g.bracu.ac.bd"]

            # 5. Business Partners
            partners_spec = [
                ("Brew & Byte Café", "Café & Dining", "Cozy espresso bar two minutes from BRAC University Gate 1 offering study seating and student snacks.", "/images/partners/cafe.svg", "https://example.com/brewbyte", "hello@brewbyte.example", "01810-112200", "Plot 14, Merul Badda, Dhaka"),
                ("Batighor Campus Press", "Books & Stationery", "Independent bookstore and rapid thesis/notes printing hub serving university students.", "/images/partners/books.svg", "https://example.com/batighor", "orders@batighor.example", "01810-223311", "Pragati Sarani, Badda, Dhaka"),
                ("Khatam Print & Bind", "Printing & Design", "Same-day poster plotting, spiral binding, and architectural sheet printing near campus.", "/images/partners/print.svg", "https://example.com/khatam", "desk@khatam.example", "01810-334422", "Middle Badda Link Road, Dhaka"),
                ("TechNest Accessories", "Tech & Gear", "Laptop stands, USB-C hubs, mechanical keyboards, and reliable student repair support.", "/images/partners/tech.svg", "https://example.com/technest", "care@technest.example", "01810-445533", "Gulshan 1 Link Road, Dhaka"),
                ("GreenBowl Kitchen", "Café & Dining", "Fresh lunch bowls, wraps, and cold-pressed juices popular with BRACU student groups.", "/images/partners/dining.svg", "https://example.com/greenbowl", "hi@greenbowl.example", "01810-556644", "Rampura Bridge South, Dhaka"),
                ("CampusFit Studio", "Wellness & Fitness", "Student-friendly gym passes, yoga workshops, and badminton court bookings.", "/images/partners/fitness.svg", "https://example.com/campusfit", "info@campusfit.example", "01810-667755", "Hatirjheel East Side, Dhaka"),
            ]
            partner_ids = {}
            for name, cat, desc, logo, web, email, phone, addr in partners_spec:
                cur.execute(
                    """
                    INSERT INTO business_partners (name, category, description, logo_url, website_url, contact_email, contact_phone, address, is_active)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, TRUE)
                    RETURNING id
                    """,
                    (name, cat, desc, logo, web, email, phone, addr),
                )
                partner_ids[name] = cur.fetchone()["id"]

            # 6. Rewards
            rewards_spec = [
                ("Brew & Byte Café", "20% Off Any Espresso & Pastry", "Enjoy 20% off your favorite iced latte, cappuccino, or croissant during weekday study breaks.", "/images/rewards/coffee.svg", 80, 50, 44, date.today() + timedelta(days=90), "Valid Sunday–Thursday on presentation of your BRACU ID and CampusCall code. One voucher per visit.", True),
                ("Batighor Campus Press", "BDT 250 Bookstore Voucher", "Redeemable on textbooks, programming guides, novels, and premium notebooks.", "/images/rewards/book.svg", 150, 40, 36, date.today() + timedelta(days=120), "Valid on orders of BDT 400 or above. Non-refundable and cannot be exchanged for cash.", True),
                ("Khatam Print & Bind", "100 Free B&W Print Pages", "Covers lecture slides, lab manuals, or draft thesis printouts with optional cover sheet.", "/images/rewards/print.svg", 100, 60, 52, date.today() + timedelta(days=60), "Single-sided or duplex A4 80gsm paper. Claim in-store before expiration date.", True),
                ("TechNest Accessories", "BDT 500 Off Laptop Accessories", "Instant discount on USB-C hubs, wireless mice, laptop sleeves, and cooling pads.", "/images/rewards/tech.svg", 260, 25, 22, date.today() + timedelta(days=150), "Minimum purchase of BDT 1,200 required. Valid at Gulshan 1 outlet only.", True),
                ("GreenBowl Kitchen", "Complimentary Power Lunch Bowl", "Claim one regular Teriyaki Chicken or Grilled Paneer Bowl with lemon iced tea.", "/images/rewards/lunch.svg", 180, 30, 25, date.today() + timedelta(days=75), "Available 12:00 PM – 4:00 PM. Show redemption code at counter before ordering.", False),
                ("CampusFit Studio", "7-Day Student Gym Trial Pass", "Full access to cardio, strength area, and one guided mobility session.", "/images/rewards/fitness.svg", 200, 20, 18, date.today() + timedelta(days=100), "For first-time members only. Bring clean indoor training shoes.", False),
                ("Brew & Byte Café", "Free Cold Brew Upgrade", "Upgrade any regular hot or iced coffee to a signature 12-hour cold brew.", "/images/rewards/coldbrew.svg", 50, 80, 72, date.today() + timedelta(days=60), "Valid once per student per week. Cannot be combined with combo discounts.", False),
                ("Batighor Campus Press", "15% Off Engineering & Arch Supplies", "Save on drafting tools, markers, graph pads, and scientific calculators.", "/images/rewards/stationery.svg", 120, 35, 35, date.today() + timedelta(days=110), "Applies to in-stock stationery items only.", False),
            ]
            reward_ids = {}
            for p_name, name, desc, img, pts, total_q, avail_q, exp, terms, feat in rewards_spec:
                cur.execute(
                    """
                    INSERT INTO rewards (
                        partner_id, name, description, image_url, required_points,
                        total_quantity, available_quantity, expiration_date,
                        terms_and_conditions, is_featured, is_active
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE)
                    RETURNING id
                    """,
                    (partner_ids[p_name], name, desc, img, pts, total_q, avail_q, exp, terms, feat),
                )
                reward_ids[name] = cur.fetchone()["id"]

            # 7. Tasks spanning all statuses
            def add_task(creator_id, cat_slug, title, desc, pts, days_offset, loc_type, loc_detail, status, acad=False, featured=False, rejected_reason=None, flagged=False, flag_reason=None, approved_by=None, created_days_ago=3, completed_days_ago=None):
                cur.execute(
                    """
                    INSERT INTO tasks (
                        creator_id, category_id, title, description, reward_points, deadline,
                        location_type, location_details, status, academic_integrity_declared,
                        is_featured, rejection_reason, is_flagged, flag_reason,
                        approved_by, approved_at, completed_at, created_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        creator_id,
                        cat_ids[cat_slug],
                        title,
                        desc,
                        pts,
                        now + timedelta(days=days_offset),
                        loc_type,
                        loc_detail,
                        status,
                        acad,
                        featured,
                        rejected_reason,
                        flagged,
                        flag_reason,
                        approved_by,
                        now - timedelta(days=max(0, created_days_ago - 1)) if approved_by else None,
                        now - timedelta(days=completed_days_ago) if completed_days_ago is not None else None,
                        now - timedelta(days=created_days_ago),
                    ),
                )
                return cur.fetchone()["id"]

            # Open (publicly visible & featured) tasks
            t_open1 = add_task(
                nusrat_id, "peer-tutoring", "CSE220 Graph Traversal Concept Walkthrough",
                "Looking for a peer tutor to walk me through BFS, DFS, and topological sort intuition using whiteboard examples before midterm prep week. Strictly concept review and practice exercises.",
                120, 6, "hybrid", "Ayesha Abed Library Study Zone 4 / Google Meet", "open",
                acad=True, featured=True, approved_by=mod1_id, created_days_ago=4,
            )
            t_open2 = add_task(
                tanvir_id, "event-assistance", "TechFest Registration Desk & Badge Support",
                "Need two friendly volunteers to help welcome participants, hand out printed lanyards, and check QR registration lists for the BRACU Business & Tech Seminar.",
                160, 8, "campus", "Main Auditorium Lobby, Ground Floor", "open",
                featured=True, approved_by=mod1_id, created_days_ago=3,
            )
            t_open3 = add_task(
                sadia_id, "technical-support", "Set Up Python, Conda & Jupyter on Windows Laptop",
                "I keep hitting PATH and SSL errors while setting up a clean Python environment for a data visualization workshop. Looking for 45 minutes of hands-on troubleshooting.",
                90, 5, "campus", "Level 6 Commons Table near Café", "open",
                featured=True, approved_by=mod2_id, created_days_ago=2,
            )
            t_open4 = add_task(
                mehedi_id, "creative-assistance", "Polish Slide Layout for Robotics Club Pitch",
                "We already wrote the complete content (12 slides) and need help cleaning up typography, spacing, and diagram alignment in Figma or PowerPoint.",
                140, 7, "online", "Online (Discord / Figma Link)", "open",
                featured=True, approved_by=mod1_id, created_days_ago=2,
            )
            t_open5 = add_task(
                nusrat_id, "lost-and-found", "Help Locate Blue Hydroflask Near UB Lab Corridor",
                "Left a matte navy water bottle with a BRACU IEEE sticker near the 8th floor electronics lab corridor on Tuesday afternoon. Please check lost-and-found desk if nearby.",
                50, 4, "campus", "Level 8, Engineering Lab Corridor", "open",
                featured=False, approved_by=mod2_id, created_days_ago=1,
            )
            t_open6 = add_task(
                rafiq_id, "volunteer-activities", "Organize Book Donation Boxes for Winter Drive",
                "Sorting and labeling around 60 donated academic textbooks by department before our student welfare club delivers them this weekend.",
                130, 9, "campus", "Student Club Activity Room, Level 5", "open",
                featured=False, approved_by=mod1_id, created_days_ago=1,
            )
            t_open7 = add_task(
                sadia_id, "study-assistance", "Convert Reading List References to APA 7th Format",
                "Need help double-checking citation formatting and DOI links for a 15-source architecture history reading compilation (not an assessed submission).",
                70, 5, "online", "Online (Shared Google Doc)", "open",
                acad=True, featured=False, approved_by=mod2_id, created_days_ago=3,
            )
            t_open8 = add_task(
                tanvir_id, "campus-assistance", "Pick Up Reserved Reference Book & Drop at Café",
                "Reserved a marketing case-study textbook at Ayesha Abed Library; stuck in an extended advising meeting and need someone to collect and hold it until 4 PM.",
                40, 3, "campus", "Library Help Desk → Ground Floor Café", "open",
                featured=False, approved_by=mod1_id, created_days_ago=1,
            )

            # Pending approval tasks (for Moderator queue)
            t_pend1 = add_task(
                mehedi_id, "technical-support", "Assist Configuring Git SSH Keys for Freshman Study Group",
                "Hosting a casual Saturday study circle and need one extra peer helper to walk 5 freshmen through SSH key setup and branch workflows on GitHub.",
                110, 10, "campus", "Computer Lab 9B, Merul Badda Campus", "pending_approval",
                created_days_ago=0,
            )
            t_pend2 = add_task(
                rafiq_id, "peer-tutoring", "EEE101 Nodal Analysis Practice Session",
                "Looking for someone to review three textbook practice problems on nodal and mesh analysis with me so I understand sign conventions clearly.",
                85, 6, "hybrid", "Quiet Study Alcove Level 7 / Zoom", "pending_approval",
                acad=True, created_days_ago=0,
            )

            # Rejected task (must NEVER show in public marketplace)
            t_rej1 = add_task(
                tanvir_id, "other", "Complete My Graded Statistics Lab Report",
                "Need someone to finish and write up my graded STA201 regression lab before tonight.",
                200, 2, "online", "Online", "rejected",
                acad=True,
                rejected_reason="Academic integrity violation: CampusCall only permits learning assistance, tutoring, and review — not completing graded work on behalf of another student.",
                approved_by=None, created_days_ago=5,
            )

            # In Progress task (accepted by Tanvir)
            t_prog1 = add_task(
                rafiq_id, "creative-assistance", "Design Event Banner for BRACU Open Source Day",
                "Create a crisp 16:9 event banner and Instagram square poster matching navy/sky branding for our upcoming campus open-source meetup.",
                150, 5, "online", "Online (Canva / Figma)", "in_progress",
                approved_by=mod1_id, created_days_ago=4,
            )
            cur.execute(
                "INSERT INTO task_assignments (task_id, student_id, status, accepted_at) VALUES (%s, %s, 'active', %s)",
                (t_prog1, tanvir_id, now - timedelta(days=1)),
            )

            # Pending Verification task (submitted by Nusrat, ready for Moderator verification)
            t_ver1 = add_task(
                sadia_id, "campus-assistance", "Photograph Campus Accessibility Ramp Signage",
                "Document existing wheelchair ramp signs and elevator directories on floors 1–4 to help the student accessibility committee update our campus map.",
                95, 4, "campus", "Main Campus Levels 1–4", "pending_verification",
                approved_by=mod1_id, created_days_ago=5,
            )
            cur.execute(
                """
                INSERT INTO task_assignments (task_id, student_id, status, accepted_at)
                VALUES (%s, %s, 'submitted', %s) RETURNING id
                """,
                (t_ver1, nusrat_id, now - timedelta(days=3)),
            )
            ver1_assign_id = cur.fetchone()["id"]
            cur.execute(
                """
                INSERT INTO task_submissions (
                    task_id, assignment_id, student_id, submission_notes, external_link, status, submitted_at
                )
                VALUES (%s, %s, %s, %s, %s, 'pending', %s)
                """,
                (
                    t_ver1, ver1_assign_id, nusrat_id,
                    "Photographed all 12 ramp directional signs and main elevator guides on Levels 1 through 4. Organized images neatly by floor folder.",
                    "https://example.com/bracu-accessibility-photos",
                    now - timedelta(hours=6),
                ),
            )

            # Completed tasks with verified submissions and reward ledger credits
            t_comp1 = add_task(
                nusrat_id, "peer-tutoring", "MAT215 Linear Algebra Eigenvalues Prep Session",
                "Hosted a 60-minute whiteboard walkthrough explaining characteristic polynomials, eigenvectors, and diagonalization with sample problems.",
                140, -1, "campus", "Library Group Room 2", "completed",
                acad=True, approved_by=mod1_id, created_days_ago=10, completed_days_ago=6,
            )
            cur.execute(
                "INSERT INTO task_assignments (task_id, student_id, status, accepted_at, completed_at) VALUES (%s, %s, 'completed', %s, %s) RETURNING id",
                (t_comp1, rafiq_id, now - timedelta(days=9), now - timedelta(days=6)),
            )
            comp1_aid = cur.fetchone()["id"]
            cur.execute(
                """
                INSERT INTO task_submissions (task_id, assignment_id, student_id, submission_notes, status, reviewed_by, review_notes, submitted_at, reviewed_at)
                VALUES (%s, %s, %s, %s, 'approved', %s, %s, %s, %s)
                """,
                (t_comp1, comp1_aid, rafiq_id, "Completed 60-min peer tutoring session and shared clean summary sheet of worked examples.", mod1_id, "Verified by both participants; great concept notes!", now - timedelta(days=7), now - timedelta(days=6)),
            )

            t_comp2 = add_task(
                tanvir_id, "technical-support", "Troubleshoot Dual-Boot Ubuntu Wi-Fi Driver",
                "Helped diagnose and install the missing firmware driver so lab Wi-Fi works reliably on Ubuntu 24.04.",
                110, -2, "campus", "Level 6 Student Lounge", "completed",
                approved_by=mod2_id, created_days_ago=8, completed_days_ago=4,
            )
            cur.execute(
                "INSERT INTO task_assignments (task_id, student_id, status, accepted_at, completed_at) VALUES (%s, %s, 'completed', %s, %s) RETURNING id",
                (t_comp2, rafiq_id, now - timedelta(days=7), now - timedelta(days=4)),
            )
            comp2_aid = cur.fetchone()["id"]
            cur.execute(
                """
                INSERT INTO task_submissions (task_id, assignment_id, student_id, submission_notes, status, reviewed_by, review_notes, submitted_at, reviewed_at)
                VALUES (%s, %s, %s, %s, 'approved', %s, %s, %s, %s)
                """,
                (t_comp2, comp2_aid, rafiq_id, "Installed linux-firmware update and verified stable connection to eduroam.", mod2_id, "Confirmed resolved.", now - timedelta(days=5), now - timedelta(days=4)),
            )

            t_comp3 = add_task(
                mehedi_id, "event-assistance", "Photography Coverage for Green Campus Tree Drive",
                "Captured 45 edited photos during the morning planting ceremony for the university sustainability newsletter.",
                160, -3, "campus", "Main Courtyard & Garden", "completed",
                approved_by=mod1_id, created_days_ago=12, completed_days_ago=7,
            )
            cur.execute(
                "INSERT INTO task_assignments (task_id, student_id, status, accepted_at, completed_at) VALUES (%s, %s, 'completed', %s, %s) RETURNING id",
                (t_comp3, nusrat_id, now - timedelta(days=11), now - timedelta(days=7)),
            )
            comp3_aid = cur.fetchone()["id"]
            cur.execute(
                """
                INSERT INTO task_submissions (task_id, assignment_id, student_id, submission_notes, status, reviewed_by, review_notes, submitted_at, reviewed_at)
                VALUES (%s, %s, %s, %s, 'approved', %s, %s, %s, %s)
                """,
                (t_comp3, comp3_aid, nusrat_id, "Uploaded curated album of 45 color-graded photos to club drive.", mod1_id, "Clean album, verified.", now - timedelta(days=8), now - timedelta(days=7)),
            )

            # 8. Seed Reward Redemptions (matching Rafiq: 150 redeemed, Nusrat: 80 redeemed)
            cur.execute(
                """
                INSERT INTO reward_redemptions (reward_id, student_id, points_spent, redemption_code, status, redeemed_at, expires_at)
                VALUES (%s, %s, 150, 'CC-B47A-91D2', 'active', %s, %s)
                RETURNING id
                """,
                (reward_ids["BDT 250 Bookstore Voucher"], rafiq_id, now - timedelta(days=3), date.today() + timedelta(days=117)),
            )
            rdm_rafiq_id = cur.fetchone()["id"]

            cur.execute(
                """
                INSERT INTO reward_redemptions (reward_id, student_id, points_spent, redemption_code, status, redeemed_at, expires_at)
                VALUES (%s, %s, 80, 'CC-7C12-4F88', 'active', %s, %s)
                RETURNING id
                """,
                (reward_ids["20% Off Any Espresso & Pastry"], nusrat_id, now - timedelta(days=2), date.today() + timedelta(days=88)),
            )
            rdm_nusrat_id = cur.fetchone()["id"]

            # 9. Points Transactions ledger (exact math matching student_profiles!)
            tx_rows = [
                # Rafiq: +50 bonus +170 prior +140 comp1 +110 comp2 = 470 earned; -150 redeemed => 320 balance
                (rafiq_id, "bonus", 50, 50, None, None, "Welcome bonus points for joining CampusCall", "BON-SEED-RAFIQ", now - timedelta(days=20)),
                (rafiq_id, "bonus", 170, 220, None, None, "Early adopter & verified campus orientation helper bonus", "BON-SEED-RAFIQ2", now - timedelta(days=14)),
                (rafiq_id, "task_reward", 140, 360, t_comp1, None, "Completed task: MAT215 Linear Algebra Eigenvalues Prep Session", "TX-TSK-SEED-1", now - timedelta(days=6)),
                (rafiq_id, "task_reward", 110, 470, t_comp2, None, "Completed task: Troubleshoot Dual-Boot Ubuntu Wi-Fi Driver", "TX-TSK-SEED-2", now - timedelta(days=4)),
                (rafiq_id, "reward_redemption", -150, 320, None, rdm_rafiq_id, "Redeemed: BDT 250 Bookstore Voucher (Batighor Campus Press)", "TX-RDM-SEED-1", now - timedelta(days=3)),
                # Nusrat: +50 +80 +160 = 290 earned; -80 redeemed => 210 balance
                (nusrat_id, "bonus", 50, 50, None, None, "Welcome bonus points for joining CampusCall", "BON-SEED-NUSRAT", now - timedelta(days=18)),
                (nusrat_id, "admin_adjustment", 80, 130, None, None, "BRACU Sustainability Week volunteer recognition", "TX-ADM-SEED-1", now - timedelta(days=11)),
                (nusrat_id, "task_reward", 160, 290, t_comp3, None, "Completed task: Photography Coverage for Green Campus Tree Drive", "TX-TSK-SEED-3", now - timedelta(days=7)),
                (nusrat_id, "reward_redemption", -80, 210, None, rdm_nusrat_id, "Redeemed: 20% Off Any Espresso & Pastry (Brew & Byte Café)", "TX-RDM-SEED-2", now - timedelta(days=2)),
                # Tanvir: 140
                (tanvir_id, "bonus", 50, 50, None, None, "Welcome bonus points for joining CampusCall", "BON-SEED-TANVIR", now - timedelta(days=15)),
                (tanvir_id, "bonus", 90, 140, None, None, "Club organizer starter recognition bonus", "BON-SEED-TANVIR2", now - timedelta(days=10)),
                # Sadia: 95
                (sadia_id, "bonus", 50, 50, None, None, "Welcome bonus points for joining CampusCall", "BON-SEED-SADIA", now - timedelta(days=12)),
                (sadia_id, "bonus", 45, 95, None, None, "Campus wayfinding contributor bonus", "BON-SEED-SADIA2", now - timedelta(days=8)),
                # Mehedi: 45
                (mehedi_id, "bonus", 45, 45, None, None, "Welcome bonus points for joining CampusCall", "BON-SEED-MEHEDI", now - timedelta(days=9)),
            ]
            for sid, ttype, delta, bal, tid, rid, desc, ref, ts in tx_rows:
                cur.execute(
                    """
                    INSERT INTO points_transactions (
                        student_id, transaction_type, points_delta, balance_after,
                        task_id, redemption_id, description, reference_code, created_by, created_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (sid, ttype, delta, bal, tid, rid, desc, ref, admin_id, ts),
                )

            # 10. Task Reports
            cur.execute(
                """
                INSERT INTO task_reports (task_id, reporter_id, reason_category, description, status, created_at)
                VALUES (%s, %s, 'misleading', %s, 'open', %s)
                """,
                (
                    t_open8, mehedi_id,
                    "Location timing seems ambiguous — please clarify whether the library desk allows third-party pickup without a signed slip.",
                    now - timedelta(hours=10),
                ),
            )
            cur.execute(
                """
                INSERT INTO task_reports (task_id, reporter_id, reason_category, description, status, handled_by, resolution_notes, resolved_at, created_at)
                VALUES (%s, %s, 'academic_dishonesty', %s, 'resolved', %s, %s, %s, %s)
                """,
                (
                    t_rej1, rafiq_id,
                    "Task explicitly requests completing a graded statistics lab report for another student.",
                    mod1_id,
                    "Task rejected immediately for academic integrity policy violation. Creator notified with guidelines.",
                    now - timedelta(days=4), now - timedelta(days=5),
                ),
            )

            # 11. Moderation Actions history
            mod_history = [
                (mod1_id, "task", t_open1, t_open1, "approve_task", "Legitimate concept walkthrough request; integrity declaration checked.", 3),
                (mod1_id, "task", t_open2, t_open2, "approve_task", "Approved seminar support task with clear campus venue.", 3),
                (mod2_id, "task", t_open3, t_open3, "approve_task", "Clear technical support task; points within range.", 2),
                (mod1_id, "task", t_rej1, t_rej1, "reject_task", "Violates academic integrity policy (graded work request).", 4),
                (mod1_id, "submission", comp1_aid, t_comp1, "verify_completion", "Verified peer tutoring session and credited 140 points.", 6),
                (mod2_id, "submission", comp2_aid, t_comp2, "verify_completion", "Confirmed Ubuntu driver fix and credited 110 points.", 4),
                (mod1_id, "submission", comp3_aid, t_comp3, "verify_completion", "Approved 45 event photographs and credited 160 points.", 7),
            ]
            for mid, ttype, target_id, tid, act, reason, days_ago in mod_history:
                cur.execute(
                    """
                    INSERT INTO moderation_actions (moderator_id, target_type, target_id, task_id, action_type, reason, metadata, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (mid, ttype, target_id, tid, act, reason, Jsonb({}), now - timedelta(days=days_ago)),
                )

            # 12. Notifications
            notifs = [
                (rafiq_id, "+110 Points Earned!", "Your completion of 'Troubleshoot Dual-Boot Ubuntu Wi-Fi Driver' was verified.", "points", "/student/points", False),
                (rafiq_id, "Voucher Ready to Claim", "Your BDT 250 Bookstore Voucher code is CC-B47A-91D2.", "reward", "/student/rewards/my", False),
                (nusrat_id, "Submission Under Review", "Moderators are reviewing your proof for 'Photograph Campus Accessibility Ramp Signage'.", "task", f"/student/tasks/{t_ver1}", False),
                (mod1_id, "2 Tasks Pending Approval", "New campus tasks are waiting in your moderation queue.", "moderation", "/moderator/approvals", False),
                (mod1_id, "1 Completion Needs Verification", "Nusrat Jahan submitted completion evidence for moderator review.", "moderation", "/moderator/verifications", False),
                (mod1_id, "1 Open Task Report", "A student flagged a task for misleading details.", "report", "/moderator/reports", False),
                (admin_id, "Platform Healthy", "CampusCall demo dataset initialized successfully with 6 active partners.", "system", "/admin/dashboard", False),
            ]
            for uid, title, msg, ntype, link, is_read in notifs:
                cur.execute(
                    """
                    INSERT INTO notifications (user_id, title, message, type, link_url, is_read)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (uid, title, msg, ntype, link, is_read),
                )

            # 13. Activity Logs
            logs = [
                (admin_id, "superadmin", "platform_seeded", "system", None, "Initialized CampusCall demonstration dataset with BRAC University tasks and partner rewards.", 14),
                (rafiq_id, "student", "task_completed", "task", t_comp1, "Rafiq Ahmed earned 140 pts completing 'MAT215 Linear Algebra Eigenvalues Prep Session'.", 6),
                (mod1_id, "moderator", "task_rejected", "task", t_rej1, "Farhana Rahman rejected a task violating academic integrity policy.", 4),
                (rafiq_id, "student", "reward_redeemed", "reward", reward_ids["BDT 250 Bookstore Voucher"], "Rafiq Ahmed redeemed BDT 250 Bookstore Voucher (CC-B47A-91D2).", 3),
                (nusrat_id, "student", "reward_redeemed", "reward", reward_ids["20% Off Any Espresso & Pastry"], "Nusrat Jahan redeemed 20% Off Any Espresso & Pastry (CC-7C12-4F88).", 2),
                (tanvir_id, "student", "task_accepted", "task", t_prog1, "Tanvir Hossain accepted 'Design Event Banner for BRACU Open Source Day'.", 1),
                (nusrat_id, "student", "submission_created", "task", t_ver1, "Nusrat Jahan submitted completion evidence for moderator verification.", 0),
            ]
            for aid, role, act, etype, eid, summary, days_ago in logs:
                cur.execute(
                    """
                    INSERT INTO activity_logs (actor_id, actor_role, action, entity_type, entity_id, summary, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (aid, role, act, etype, eid, summary, now - timedelta(days=days_ago)),
                )

            # 14. Contact message sample
            cur.execute(
                """
                INSERT INTO contact_messages (full_name, email, subject, message, status)
                VALUES ('Arifur Rahman', 'arifur@bracu-cafe.example', 'Partner Offer Inquiry', 'We run a student coffee kiosk near Gate 2 and would love to offer weekly vouchers on CampusCall.', 'new')
                """
            )

        conn.commit()
    print("[seed] CampusCall demonstration data seeded successfully.")
