PYTHON_EXTENSIONS = frozenset({
    ".py"
})


JAVASCRIPT_EXTENSIONS = frozenset({
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".mjs",
    ".cjs"
})


PYTHON_ENTRY_FILENAMES = frozenset({
    "main.py",
    "app.py",
    "server.py",
    "run.py",
    "manage.py",
    "wsgi.py",
    "asgi.py",
    "__main__.py",
    "streamlit_app.py"
})


JAVASCRIPT_ENTRY_FILENAMES = frozenset({
    "main.js",
    "main.jsx",
    "main.ts",
    "main.tsx",
    "index.js",
    "index.jsx",
    "index.ts",
    "index.tsx",
    "server.js",
    "server.ts",
    "app.js",
    "app.ts"
})


ENTRY_MANIFESTS = frozenset({
    "package.json",
    "pyproject.toml"
})


NPM_STARTUP_SCRIPTS = frozenset({
    "start",
    "dev",
    "serve",
    "preview"
})


PYTHON_APPLICATION_CONSTRUCTORS = {
    "fastapi.FastAPI": "fastapi",
    "flask.Flask": "flask",
    "django.core.wsgi.get_wsgi_application": "django_wsgi",
    "django.core.asgi.get_asgi_application": "django_asgi"
}


STREAMLIT_UI_FUNCTIONS = frozenset({
    "title",
    "header",
    "write",
    "markdown",
    "button",
    "text_input",
    "sidebar",
    "set_page_config"
})


TEST_DIRECTORIES = frozenset({
    "test",
    "tests",
    "__tests__",
    "testing"
})


MAX_AST_NODES = 50000

MAX_ENTRY_POINTS = 2000