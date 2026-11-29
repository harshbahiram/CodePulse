PYTHON_FRAMEWORKS = {
    "fastapi": ("FastAPI", "backend", "Python"),
    "django": ("Django", "backend", "Python"),
    "flask": ("Flask", "backend", "Python"),
    "starlette": ("Starlette", "backend", "Python"),
    "tornado": ("Tornado", "backend", "Python"),
    "streamlit": ("Streamlit", "application", "Python"),
    "gradio": ("Gradio", "application", "Python"),
    "torch": ("PyTorch", "machine_learning", "Python"),
    "tensorflow": ("TensorFlow", "machine_learning", "Python"),
    "scikit-learn": ("Scikit-learn", "machine_learning", "Python")
}


PYTHON_IMPORT_ALIASES = {
    "sklearn": "scikit-learn"
}


JAVASCRIPT_FRAMEWORKS = {
    "react": ("React", "frontend", "JavaScript"),
    "vue": ("Vue", "frontend", "JavaScript"),
    "@angular/core": ("Angular", "frontend", "TypeScript"),
    "svelte": ("Svelte", "frontend", "JavaScript"),
    "next": ("Next.js", "full_stack", "JavaScript"),
    "nuxt": ("Nuxt", "full_stack", "JavaScript"),
    "express": ("Express", "backend", "JavaScript"),
    "@nestjs/core": ("NestJS", "backend", "TypeScript")
}


FRAMEWORK_CONFIG_FILES = {
    "next.config.js": JAVASCRIPT_FRAMEWORKS["next"],
    "next.config.mjs": JAVASCRIPT_FRAMEWORKS["next"],
    "next.config.ts": JAVASCRIPT_FRAMEWORKS["next"],

    "nuxt.config.js": JAVASCRIPT_FRAMEWORKS["nuxt"],
    "nuxt.config.ts": JAVASCRIPT_FRAMEWORKS["nuxt"],

    "angular.json": JAVASCRIPT_FRAMEWORKS["@angular/core"],

    "svelte.config.js": JAVASCRIPT_FRAMEWORKS["svelte"],
    "svelte.config.ts": JAVASCRIPT_FRAMEWORKS["svelte"]
}


SPRING_BOOT_FRAMEWORK = (
    "Spring Boot",
    "backend",
    "Java"
)


EVIDENCE_SCORES = {
    "dependency": 60,
    "source_import": 40,
    "configuration": 30
}


HIGH_CONFIDENCE_THRESHOLD = 80

MEDIUM_CONFIDENCE_THRESHOLD = 50