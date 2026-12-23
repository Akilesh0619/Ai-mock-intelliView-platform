import re
from services.gemini_service import GeminiError, call_gemini_json

# Comprehensive local fallback question bank across all 10 roles and 4 categories
ROLE_QUESTION_BANK = {
    "Python Developer": {
        "Technical Interview": [
            ("Explain the difference between lists, tuples, sets, and dictionaries in Python, including their time complexities for lookup.", "Python Data Structures"),
            ("How does Python's Global Interpreter Lock (GIL) work, and when should you use multiprocessing instead of threading?", "Concurrency & GIL"),
            ("Explain decorators and context managers in Python and describe a practical use case for each.", "Python Language Features"),
            ("How does Python manage memory and garbage collection under the hood?", "Memory Management"),
            ("Compare generators and iterators in Python. Why are generators useful for large datasets?", "Generators & Iterators"),
            ("What is the difference between `@staticmethod`, `@classmethod`, and instance methods?", "OOP in Python"),
            ("How do you optimize slow SQLAlchemy or database queries in a Flask/Python backend?", "Database Optimization"),
            ("Explain `asyncio` event loops and coroutines. When are async endpoints preferable to sync ones?", "Async Python"),
        ],
        "Coding Interview": [
            ("Write or walk through a Python function that finds the longest substring without repeating characters and explain its time and space complexity.", "Algorithms & Strings"),
            ("Design an LRU Cache in Python supporting O(1) `get` and `put` operations.", "Data Structures Design"),
            ("Given a list of log timestamps and user IDs, explain how you would implement a sliding-window rate limiter in Python.", "Problem Solving"),
            ("How would you merge `k` sorted lists efficiently in Python? Analyze the complexity.", "Heaps & Sorting"),
            ("Write a Python generator that reads and aggregates error counts from a 10 GB log file without loading it into memory.", "Streaming & File I/O"),
        ],
    },
    "Java Developer": {
        "Technical Interview": [
            ("Explain how the JVM memory model divides heap, stack, and metaspace, and how garbage collection works.", "JVM Internals"),
            ("Compare `HashMap`, `LinkedHashMap`, and `ConcurrentHashMap` in Java.", "Java Collections"),
            ("What are the key differences between interfaces, abstract classes, and Java records?", "OOP & Java Features"),
            ("Explain Spring Boot dependency injection and how `@Transactional` manages database boundaries.", "Spring Framework"),
            ("How do Java Streams and Optional improve code safety and readability, and what pitfalls should be avoided?", "Java 8+ Streams"),
            ("Explain thread synchronization, `volatile`, and `CompletableFuture` in Java concurrency.", "Java Concurrency"),
        ],
        "Coding Interview": [
            ("How would you implement a thread-safe singleton or producer-consumer queue in Java?", "Concurrency Coding"),
            ("Given an array of integers, describe an O(n) algorithm to find all pairs or subarrays summing to a target.", "Arrays & Hashing"),
            ("Implement a custom comparator and explain how `equals()` and `hashCode()` must stay consistent.", "Java Core Contracts"),
            ("Describe how to detect a cycle in a directed graph using DFS in Java.", "Graph Algorithms"),
            ("Write logic to group anagrams from a list of strings using Java collections and analyze complexity.", "Strings & Maps"),
        ],
    },
    "Web Developer": {
        "Technical Interview": [
            ("Explain the full lifecycle of an HTTP request from browser DNS lookup to server response and rendering.", "Web Architecture"),
            ("Compare cookies, localStorage, and sessionStorage, including their security implications against XSS and CSRF.", "Web Security"),
            ("How do CORS preflight requests work, and how should a backend configure CORS safely?", "HTTP & CORS"),
            ("Explain semantic HTML, accessibility (ARIA), and why they matter for modern web applications.", "HTML & Accessibility"),
            ("What strategies improve web page performance such as Core Web Vitals, caching headers, and asset bundling?", "Web Performance"),
            ("Compare RESTful API design principles with GraphQL and WebSockets.", "Web APIs"),
        ],
        "Coding Interview": [
            ("How would you implement a debounced search input in vanilla JavaScript to prevent excessive API calls?", "JavaScript Async"),
            ("Describe how to build a responsive card grid that adapts cleanly from mobile to desktop without layout shift.", "CSS Layout"),
            ("Write a JavaScript function to flatten a deeply nested JSON object while preserving dot-notation keys.", "JavaScript Data Manipulation"),
            ("How would you handle pagination and optimistic UI updates when submitting form data via `fetch`?", "Frontend State"),
            ("Implement a simple client-side event emitter or pub/sub utility in JavaScript.", "Design Patterns"),
        ],
    },
    "Frontend Developer": {
        "Technical Interview": [
            ("Explain the JavaScript event loop, call stack, microtask queue, and macrotask queue with an example.", "JavaScript Runtime"),
            ("Compare CSS Flexbox and CSS Grid and explain when you choose one over the other.", "CSS Architecture"),
            ("How does browser rendering work (DOM, CSSOM, layout, paint, composite), and what causes reflows?", "Browser Rendering"),
            ("Explain closures, `this` binding, and prototypal inheritance in JavaScript.", "Core JavaScript"),
            ("How do you prevent XSS vulnerabilities when rendering user-generated content in the DOM?", "Frontend Security"),
            ("Explain state management, memoization, and code splitting in modern component-based UIs.", "UI Architecture"),
        ],
        "Coding Interview": [
            ("Implement a `throttle` and `debounce` function in JavaScript and explain their differences.", "JavaScript Utilities"),
            ("How would you build an accessible modal dialog supporting keyboard navigation, Escape key, and focus trapping?", "UI Engineering"),
            ("Write a function to deep-clone an object handling arrays, nested objects, and circular references.", "JavaScript Algorithms"),
            ("Describe how to implement infinite scroll efficiently using IntersectionObserver.", "Browser APIs"),
            ("Given an array of API promises, implement `Promise.allSettled` behavior from scratch.", "Promises & Async"),
        ],
    },
    "Backend Developer": {
        "Technical Interview": [
            ("Explain ACID properties in relational databases and how isolation levels prevent dirty or phantom reads.", "Databases & ACID"),
            ("How do B-Tree database indexes speed up reads, and when can over-indexing hurt write performance?", "Database Indexing"),
            ("Compare authentication strategies: stateful server sessions vs stateless JWTs, including revocation tradeoffs.", "Authentication & Security"),
            ("How do you design idempotent REST endpoints for payment or order creation workflows?", "API Design"),
            ("Explain caching patterns (cache-aside, write-through) and how you handle cache invalidation.", "Caching & Scalability"),
            ("How do you protect a backend service against SQL injection, rate-limit abuse, and N+1 queries?", "Backend Reliability"),
        ],
        "Coding Interview": [
            ("Design the database schema and API endpoints for a URL shortener or rate-limited API gateway.", "System & API Design"),
            ("How would you implement cursor-based pagination vs offset pagination in SQL, and why?", "SQL & Pagination"),
            ("Write a function to validate balanced brackets or parse a structured configuration payload.", "Backend Algorithms"),
            ("Describe how to safely process background webhook retries with exponential backoff and dead-letter queues.", "Distributed Systems"),
            ("Given an event log table, write an SQL query to compute daily active users and 7-day retention.", "SQL Analytics"),
        ],
    },
    "Data Analyst": {
        "Technical Interview": [
            ("Explain the difference between `WHERE` and `HAVING`, and between `INNER JOIN`, `LEFT JOIN`, and `FULL OUTER JOIN` in SQL.", "SQL Fundamentals"),
            ("How do SQL window functions like `ROW_NUMBER()`, `RANK()`, and `LAG()` differ from `GROUP BY`?", "Advanced SQL"),
            ("How do you handle missing values, outliers, and duplicate records when cleaning a business dataset?", "Data Cleaning"),
            ("Compare mean, median, standard deviation, and IQR when summarizing skewed revenue data.", "Descriptive Statistics"),
            ("How do you choose the right chart type to present trends, distributions, and KPI comparisons to executives?", "Data Visualization"),
            ("Explain A/B testing basics: hypothesis formulation, p-value, statistical significance, and sample size.", "Experimentation & Stats"),
        ],
        "Coding Interview": [
            ("Write an SQL query to find the top 3 highest-revenue products per category using window functions.", "SQL Querying"),
            ("Using Python/pandas, how would you compute month-over-month revenue growth from a transactions table?", "Pandas & Python"),
            ("Given an orders table with NULL shipping dates, write SQL to calculate average fulfillment time safely.", "SQL Data Quality"),
            ("Explain how you would detect anomalies in daily signup counts using z-scores or rolling averages.", "Statistical Analysis"),
            ("Write an SQL query to identify customers who made purchases in January but churned in February.", "Cohort Analysis"),
        ],
    },
    "Data Scientist": {
        "Technical Interview": [
            ("Explain the bias-variance tradeoff and how regularization (L1 vs L2) affects model generalization.", "ML Theory"),
            ("Compare precision, recall, F1-score, and ROC-AUC. Which metric matters most on imbalanced fraud datasets?", "Model Evaluation"),
            ("How do Random Forests and Gradient Boosted Trees (XGBoost/LightGBM) differ in training and error reduction?", "Ensemble Methods"),
            ("Explain cross-validation and how data leakage occurs during preprocessing and feature scaling.", "Validation & Leakage"),
            ("How do you handle class imbalance, multicollinearity, and high-cardinality categorical features?", "Feature Engineering"),
            ("Explain hypothesis testing, confidence intervals, and Type I vs Type II errors.", "Statistics"),
        ],
        "Coding Interview": [
            ("Walk through implementing K-Means clustering or linear regression gradient descent from scratch in Python.", "ML Algorithms"),
            ("Given a dataset with missing timestamps and noisy sensor readings, outline your end-to-end modeling pipeline.", "Applied Data Science"),
            ("Write Python code logic to compute precision, recall, and confusion matrix values without external metrics libraries.", "Evaluation Metrics"),
            ("How would you design an A/B experiment and detect novelty effects or peeking bias?", "Experiment Design"),
            ("Describe how you would select features and tune hyperparameters without overfitting the validation set.", "Model Tuning"),
        ],
    },
    "AI/ML Engineer": {
        "Technical Interview": [
            ("Explain the Transformer self-attention mechanism and why positional encodings are required.", "Deep Learning & LLMs"),
            ("How does Retrieval-Augmented Generation (RAG) reduce hallucinations, and how do you evaluate retrieval quality?", "RAG & GenAI"),
            ("Compare fine-tuning, LoRA/PEFT, and prompt engineering for adapting foundation models.", "Model Adaptation"),
            ("How do you serve ML models in production with low latency, batching, and drift monitoring?", "MLOps & Serving"),
            ("Explain embeddings, vector similarity metrics (cosine vs dot product), and chunking tradeoffs.", "Vector Search"),
            ("How do you validate structured JSON outputs and guard against prompt injection in LLM applications?", "AI Safety & Reliability"),
        ],
        "Coding Interview": [
            ("Write Python logic to compute cosine similarity between query embeddings and document vectors efficiently.", "Vector Math"),
            ("Design a production RAG pipeline including ingestion, chunking, indexing, reranking, and evaluation.", "AI System Design"),
            ("How would you implement semantic caching and token-budget management for an LLM microservice?", "LLM Optimization"),
            ("Describe how to detect data drift and concept drift in a deployed classification model.", "Production Monitoring"),
            ("Implement a batched inference queue with timeout and fallback handling in Python.", "ML Serving"),
        ],
    },
    "Software Engineer": {
        "Technical Interview": [
            ("Explain SOLID principles with concrete examples of how they make codebases easier to maintain.", "Software Design"),
            ("Compare monolith and microservices architectures, including operational complexity and data consistency tradeoffs.", "System Architecture"),
            ("How do you design automated tests (unit, integration, end-to-end) and decide what to mock?", "Testing Strategy"),
            ("Explain time and space complexity analysis using Big-O notation and give examples of O(n log n) vs O(n^2).", "Algorithms & Complexity"),
            ("How do Git branching strategies, code reviews, and CI/CD pipelines ensure safe deployments?", "Engineering Practices"),
            ("Describe how load balancers, connection pools, and rate limiters protect distributed systems.", "Scalability"),
        ],
        "Coding Interview": [
            ("Given an array of meeting intervals, explain how to merge overlapping intervals and analyze complexity.", "Intervals & Sorting"),
            ("Implement breadth-first search (BFS) to find the shortest path in an unweighted graph.", "Graphs"),
            ("How would you design a thread-safe task scheduler or notification queue?", "Concurrency & Design"),
            ("Given a binary tree, describe how to validate whether it is a valid Binary Search Tree.", "Trees"),
            ("Write an algorithm to detect duplicates or find the first non-repeating character in a stream.", "Hashing & Streams"),
        ],
    },
    "Full Stack Developer": {
        "Technical Interview": [
            ("Trace how authentication state flows between a frontend client, Flask/REST API, and relational database.", "Full Stack Auth"),
            ("How do you structure validation across both client-side forms and server-side API endpoints?", "Validation & Security"),
            ("Explain database migrations, foreign key constraints, and transaction rollback handling on multi-step writes.", "Database Engineering"),
            ("How do you debug a slow user flow spanning frontend rendering, network latency, and SQL queries?", "Full Stack Debugging"),
            ("Compare server-side rendering (Jinja/SSR) with Single Page Applications (SPA) for SEO and interactivity.", "Web Architecture"),
            ("How do you handle file uploads securely from browser form validation to backend storage?", "File Handling"),
        ],
        "Coding Interview": [
            ("Design the schema, REST endpoints, and frontend state for a live search and filterable dashboard.", "Full Stack Design"),
            ("Write a Python backend function and matching JS fetch handler that prevents duplicate form submissions.", "Concurrency & UX"),
            ("How would you implement role-based access control and ownership checks across API endpoints?", "Authorization"),
            ("Write an algorithm to paginate and sort a dataset efficiently on the server side.", "Backend Logic"),
            ("Describe how to structure error handling and retry logic between a frontend client and an external AI API.", "Resilience"),
        ],
    },
}

GENERIC_CATEGORY_BANK = {
    "HR Interview": [
        ("Tell me about yourself and what motivates you to pursue this role.", "Background & Motivation"),
        ("What are your greatest technical strengths, and which area are you actively working to improve?", "Self-Awareness"),
        ("Why are you interested in joining a product-focused engineering team, and what do you look for in a role?", "Role Alignment"),
        ("Describe a project you are most proud of and the specific contribution you made.", "Project Ownership"),
        ("How do you stay current with new tools and technologies without getting overwhelmed?", "Continuous Learning"),
        ("Where do you see your career growing over the next two to three years?", "Career Goals"),
        ("How do you handle tight deadlines when multiple priorities compete for your attention?", "Time Management"),
        ("Tell me about how you respond when you receive constructive feedback during a code review or evaluation.", "Coachability"),
    ],
    "Behavioral Interview": [
        ("Tell me about a time you faced a difficult technical bug or blocker. How did you diagnose and resolve it?", "Problem Resolution"),
        ("Describe a situation where you disagreed with a teammate on a technical approach. How did you reach alignment?", "Team Collaboration"),
        ("Share an example of a time you made a mistake in code or analysis. What happened and what did you change afterward?", "Accountability"),
        ("Tell me about a project where requirements changed midway. How did you adapt your plan?", "Adaptability"),
        ("Describe a time you had to learn an unfamiliar technology quickly to deliver a feature or deadline.", "Fast Learning"),
        ("Give an example of how you communicated a complex technical tradeoff to a non-technical stakeholder.", "Communication"),
        ("Tell me about a time you took initiative to improve an existing process, test suite, or user experience.", "Ownership"),
        ("Describe a stressful release or deadline situation and how you kept quality high.", "Composure"),
    ],
}


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", "", text.lower())).strip()


def _fallback_questions(
    job_role: str,
    interview_type: str,
    difficulty: str,
    total_questions: int,
    resume_skills: list[str] | None = None,
) -> list[dict]:
    role_bank = ROLE_QUESTION_BANK.get(job_role, ROLE_QUESTION_BANK["Software Engineer"])

    if interview_type in ("HR Interview", "Behavioral Interview"):
        pool = list(GENERIC_CATEGORY_BANK[interview_type])
        # Mix 1-2 role-relevant HR/behavioral prompts
        pool.append(
            (
                f"What specific challenges in a {job_role} role excite you the most, and how has your experience prepared you for them?",
                f"{job_role} Readiness",
            )
        )
        pool.append(
            (
                f"Describe a project relevant to {job_role} where you balanced code quality with delivery speed.",
                "Delivery & Quality",
            )
        )
    elif interview_type == "Coding Interview":
        pool = list(role_bank.get("Coding Interview", [])) + list(role_bank.get("Technical Interview", []))
    else:
        pool = list(role_bank.get("Technical Interview", [])) + list(role_bank.get("Coding Interview", []))

    if resume_skills:
        skill_list = ", ".join(resume_skills[:4])
        pool.insert(
            0,
            (
                f"Your resume highlights experience with {skill_list}. Walk through a real project where you applied {resume_skills[0]} and explain a key architectural or debugging decision you made.",
                f"Resume: {resume_skills[0]}",
            ),
        )
        if len(resume_skills) > 1:
            pool.insert(
                2,
                (
                    f"How have you combined {resume_skills[0]} and {resume_skills[1]} in practice, and what tradeoffs or performance considerations did you encounter?",
                    f"Resume: {resume_skills[1]}",
                ),
            )

    # Expand deterministically if 15 questions requested
    if len(pool) < total_questions:
        extra_hr = GENERIC_CATEGORY_BANK["Behavioral Interview"] + GENERIC_CATEGORY_BANK["HR Interview"]
        pool.extend(extra_hr)

    selected = []
    seen = set()
    for q_text, topic in pool:
        norm = _normalize(q_text)
        if norm in seen:
            continue
        seen.add(norm)
        prefix = ""
        if difficulty == "Advanced" and interview_type in ("Technical Interview", "Coding Interview"):
            prefix = "[Advanced Focus] "
        selected.append(
            {
                "question_text": f"{prefix}{q_text}".strip(),
                "question_type": interview_type,
                "topic_tag": topic,
                "question_order": len(selected) + 1,
            }
        )
        if len(selected) >= total_questions:
            break

    return selected


def generate_interview_questions(
    job_role: str,
    interview_type: str,
    difficulty: str,
    total_questions: int,
    experience_level: str = "Fresher / Entry-Level",
    resume_summary: str = "",
    resume_skills: list[str] | None = None,
    force_fallback: bool = False,
) -> tuple[list[dict], str, str | None]:
    """
    Generate structured interview questions via Gemini API with validation,
    deduplication, and local question bank fallback.
    Returns: (questions_list, source, warning_message)
    """
    resume_skills = resume_skills or []

    if force_fallback:
        return (
            _fallback_questions(job_role, interview_type, difficulty, total_questions, resume_skills),
            "fallback_question_bank",
            "Loaded questions from the local fallback question bank.",
        )

    system_instruction = (
        "You are an expert technical and HR interviewer for IntelliView AI. "
        "Generate clear, realistic, non-duplicate interview questions tailored to the candidate's role, "
        "category, difficulty, experience level, and resume (only if provided). "
        "Return strict JSON matching: "
        '{"questions": [{"question_text": "...", "question_type": "...", "topic_tag": "..."}]}.'
    )

    resume_context = "No resume provided."
    if resume_summary or resume_skills:
        resume_context = (
            f"Candidate Resume Skills: {', '.join(resume_skills[:12]) if resume_skills else 'None listed'}\n"
            f"Candidate Resume Summary: {resume_summary[:1200]}"
        )

    prompt = (
        f"Generate exactly {total_questions} distinct interview questions.\n"
        f"Job Role: {job_role}\n"
        f"Interview Category: {interview_type}\n"
        f"Difficulty Level: {difficulty}\n"
        f"Candidate Experience Level: {experience_level}\n"
        f"{resume_context}\n\n"
        "Requirements:\n"
        "- Do not repeat or rephrase the same question.\n"
        "- Keep each question concise, clear, and answerable in a live interview.\n"
        "- If resume skills/summary are provided, tailor at least 2 questions directly to skills explicitly mentioned in the resume without inventing unmentioned experience.\n"
        "- Return ONLY valid JSON with a 'questions' array of exact length "
        f"{total_questions}."
    )

    try:
        payload = call_gemini_json(prompt=prompt, system_instruction=system_instruction, temperature=0.5)
        raw_questions = payload.get("questions") if isinstance(payload, dict) else payload
        if not isinstance(raw_questions, list) or not raw_questions:
            raise GeminiError("invalid_schema", "Gemini did not return a valid 'questions' list.", 502)

        validated = []
        seen = set()
        for item in raw_questions:
            if not isinstance(item, dict):
                continue
            q_text = str(item.get("question_text") or "").strip()
            if len(q_text) < 12:
                continue
            norm = _normalize(q_text)
            if norm in seen:
                continue
            seen.add(norm)
            validated.append(
                {
                    "question_text": q_text,
                    "question_type": str(item.get("question_type") or interview_type).strip()[:80],
                    "topic_tag": str(item.get("topic_tag") or job_role).strip()[:100],
                    "question_order": len(validated) + 1,
                }
            )
            if len(validated) >= total_questions:
                break

        if len(validated) < total_questions:
            # Top up with non-duplicate fallback questions so user always gets requested count
            top_up = _fallback_questions(job_role, interview_type, difficulty, total_questions + 5, resume_skills)
            for fq in top_up:
                norm = _normalize(fq["question_text"])
                if norm not in seen:
                    seen.add(norm)
                    fq["question_order"] = len(validated) + 1
                    validated.append(fq)
                if len(validated) >= total_questions:
                    break

        return validated, "gemini_ai", None

    except GeminiError as exc:
        fallback = _fallback_questions(job_role, interview_type, difficulty, total_questions, resume_skills)
        return (
            fallback,
            "fallback_question_bank",
            f"Gemini AI unavailable ({exc.message}) — loaded curated local question bank instead. You can retry AI generation anytime.",
        )
