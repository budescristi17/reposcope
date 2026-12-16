"""Render the offline report using package resources only."""

from importlib.resources import files

from jinja2 import Environment


def render(data: dict) -> str:
    root = files(__package__)
    template = Environment(autoescape=True).from_string(
        root.joinpath("template.html").read_text(encoding="utf-8")
    )
    return template.render(
        data=data,
        css=root.joinpath("styles.css").read_text(encoding="utf-8"),
        js=root.joinpath("app.js").read_text(encoding="utf-8"),
    )
