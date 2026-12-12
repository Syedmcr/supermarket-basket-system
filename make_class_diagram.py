"""Generates the class diagram from the code itself, so it can never drift from what was built (R-1.1, R-8;
design D-71, exception E-11).

Every project module is imported and `inspect` lists the classes defined in it, their parent classes, their own
methods, the project classes each one creates (a class name followed by "(" in its source, not after a "." such
as st.Page) and the project classes it is given when created (the type hints of its __init__). Error classes are
left out of the boxes and listed in a note, since every one simply inherits BasketSystemError.

Writes evidence/class_diagram.mmd (Mermaid text, rendered by GitHub and many Markdown viewers) and
evidence/class_diagram.png (drawn with networkx and matplotlib).

Run from the project folder:  python make_class_diagram.py
"""

import importlib
import inspect
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

EVIDENCE = "evidence"
SKIPPED = ("make_", "test_")  # evidence scripts and tests are not part of the system's design


def project_modules(folder: str = ".") -> list[str]:
    """The names of the project's own Python modules, alphabetically (tests and evidence scripts left out)."""
    return sorted(name[:-3] for name in os.listdir(folder)
                  if name.endswith(".py") and not name.startswith(SKIPPED))


def collect_classes(modules: list[str]) -> dict[str, dict]:
    """{class name: {"module", "bases" (project parents), "methods" (its own, in source order), "creates",
    "error"}} for every class defined in the modules."""
    found = {}
    for module_name in modules:
        module = importlib.import_module(module_name)
        for name, cls in inspect.getmembers(module, inspect.isclass):
            if cls.__module__ != module_name:
                continue  # imported from another module, so listed there
            methods = [method for method, value in cls.__dict__.items()
                       if inspect.isfunction(value) or isinstance(value, staticmethod)]
            found[name] = {"module": module_name, "class": cls, "methods": methods,
                           "error": issubclass(cls, BaseException), "source": inspect.getsource(cls)}
    for name, info in found.items():
        info["bases"] = [base.__name__ for base in info["class"].__bases__ if base.__name__ in found]
        info["creates"] = sorted(other for other in found if other != name and not found[other]["error"]
                                 and creates(info["source"], other) and other not in info["bases"])
        info["given"] = sorted(other for other in given(info["class"])
                               if other in found and other != name and other not in info["creates"])
    return found


def creates(source: str, other: str) -> bool:
    """True if the source calls other(…) itself: the name followed by "(" and not part of a longer name or an
    attribute such as st.Page(…)."""
    start = source.find(other + "(")
    while start != -1:
        before = source[start - 1] if start > 0 else " "
        if not (before.isalnum() or before in "._"):
            return True
        start = source.find(other + "(", start + 1)
    return False


def given(cls) -> list[str]:
    """The class names in the type hints of a class's own __init__ (what it is handed when it is created)."""
    if "__init__" not in cls.__dict__:
        return []
    names = []
    for parameter in inspect.signature(cls.__init__).parameters.values():
        hint = parameter.annotation
        text = hint if isinstance(hint, str) else getattr(hint, "__name__", str(hint))
        for part in str(text).replace("|", " ").replace("[", " ").replace("]", " ").replace(".", " ").split():
            if part not in names:
                names.append(part)
    return names


def mermaid(classes: dict[str, dict]) -> str:
    """The diagram as Mermaid classDiagram text: each class with its methods, inheritance (<|--) and creation
    (*-- composition), with the error classes in a note."""
    lines = ["classDiagram"]
    for name, info in classes.items():
        if info["error"]:
            continue
        lines.append(f"    class {name} {{")
        lines.append(f"        <<{info['module']}.py>>")
        for method in info["methods"]:
            lines.append(f"        +{method}()")
        lines.append("    }")
    for name, info in classes.items():
        if info["error"]:
            continue
        for base in info["bases"]:
            lines.append(f"    {base} <|-- {name}")
        for other in info["creates"]:
            lines.append(f"    {name} *-- {other} : creates")
        for other in info["given"]:
            lines.append(f"    {name} o-- {other} : is given")
    errors = sorted(name for name, info in classes.items() if info["error"] and name != "BasketSystemError")
    lines.append(f"    note \"Errors: {', '.join(errors)} all inherit BasketSystemError\"")
    return "\n".join(lines) + "\n"


def panels(classes: dict[str, dict]) -> list[tuple[str, list[str]]]:
    """Splits the classes into two pictures so each stays readable: the dashboard (Dashboard, Page, every page, what
    the pages create and what they are given) and the system (every other class)."""
    shown = [name for name, info in classes.items() if not info["error"]]
    pages = [name for name in shown if name == "Page" or "Page" in classes[name]["bases"]]
    dashboard = ["Dashboard"] + pages
    for name in list(dashboard):
        for other in classes[name]["creates"] + classes[name]["given"]:
            if other not in dashboard:
                dashboard.append(other)
    system = [name for name in shown if name not in ["Dashboard"] + pages]
    return [("Dashboard: the pages and what they use", dashboard), ("System: services and data structures", system)]


def links(classes: dict[str, dict], names: list[str]) -> list[tuple[str, str, str]]:
    """(from, to, kind) for every link between two classes in the same picture."""
    found = []
    for name in names:
        for other in classes[name]["creates"]:
            found.append((name, other, "creates"))
        for base in classes[name]["bases"]:
            found.append((name, base, "inherits"))
        for other in classes[name]["given"]:
            found.append((name, other, "is given"))
    return [(a, b, kind) for a, b, kind in found if a in names and b in names]


def layers(classes: dict[str, dict], names: list[str] | None = None) -> dict[str, int]:
    """A row for each class: one below the lowest class that creates it, and children one below their parent."""
    shown = names if names is not None else [name for name, info in classes.items() if not info["error"]]
    row = {name: 0 for name in shown}
    for _ in range(len(shown)):  # repeat until nothing moves (at most once per class)
        changed = False
        for name in shown:
            for other in classes[name]["creates"] + [child for child in shown if name in classes[child]["bases"]]:
                if other in row and row[other] < row[name] + 1:
                    row[other] = row[name] + 1
                    changed = True
        if not changed:
            break
    return row


def positions(classes: dict[str, dict], names: list[str]) -> dict[str, tuple[float, float]]:
    """Spreads each row evenly across the width; each row is ordered by the average position of the classes above
    that link to it, so lines cross less."""
    rows = layers(classes, names)
    placed: dict[str, tuple[float, float]] = {}
    for row in range(max(rows.values()) + 1):
        members = [name for name in names if rows[name] == row]
        def above(name):
            xs = [placed[a][0] for a, b, _ in links(classes, names) if b == name and a in placed]
            xs += [placed[b][0] for a, b, kind in links(classes, names) if a == name and kind == "inherits" and b in placed]
            return sum(xs) / len(xs) if xs else 0.5
        members.sort(key=lambda name: (above(name), name))
        for index, name in enumerate(members):
            placed[name] = ((index + 0.5) / len(members), -row)
    return placed


STYLES = {"creates": ("solid", "#2A8CC4"), "inherits": ("dashed", "#5E8C00"), "is given": ("dotted", "#8A919C")}


def draw(classes: dict[str, dict], path: str) -> None:
    """Draws each panel's classes as boxes in rows, with solid arrows for "creates", dashed for "inherits" and
    dotted for "is given"."""
    parts = panels(classes)
    heights = [max(layers(classes, names).values()) + 1 for _, names in parts]
    figure, all_axes = plt.subplots(len(parts), 1, figsize=(24, 4.2 * sum(heights)),
                                    gridspec_kw={"height_ratios": heights})
    for axes, (title, names) in zip(all_axes, parts):
        place = positions(classes, names)
        for a, b, kind in links(classes, names):
            style, colour = STYLES[kind]
            axes.annotate("", xy=place[b], xytext=place[a],
                          arrowprops={"arrowstyle": "-|>", "linestyle": style, "color": colour, "lw": 1.0,
                                      "shrinkA": 16, "shrinkB": 16,
                                      # a link within one row bends upwards so it does not run through the boxes
                                      "connectionstyle": "arc3,rad=-0.25" if place[a][1] == place[b][1] else "arc3"})
        for name, (x, y) in place.items():
            axes.text(x, y, f"{name}\n{len(classes[name]['methods'])} methods", ha="center", va="center",
                      fontsize=9, bbox={"boxstyle": "round,pad=0.45", "facecolor": "#F4F6F8", "edgecolor": "#121417"})
        lowest = min(y for _, y in place.values())
        axes.set_xlim(0, 1)
        axes.set_ylim(lowest - 0.5, 0.5)
        axes.set_title(title, fontsize=13, loc="left")
        axes.axis("off")
    for kind, (style, colour) in STYLES.items():
        all_axes[-1].plot([], [], color=colour, linestyle=style, label={"creates": "creates (composition)",
                          "inherits": "inherits from", "is given": "is given when created (aggregation)"}[kind])
    all_axes[-1].legend(loc="lower left", fontsize=10)
    errors = sorted(name for name, info in classes.items() if info["error"] and name != "BasketSystemError")
    figure.suptitle(f"Class diagram generated from the code — {sum(1 for info in classes.values() if not info['error'])}"
                    f" classes, plus {len(errors)} error classes that inherit BasketSystemError", fontsize=15)
    figure.tight_layout()
    figure.savefig(path, dpi=130)
    plt.close(figure)


if __name__ == "__main__":
    os.makedirs(EVIDENCE, exist_ok=True)
    collected = collect_classes(project_modules())
    with open(os.path.join(EVIDENCE, "class_diagram.mmd"), "w", encoding="utf-8") as file:
        file.write(mermaid(collected))
    draw(collected, os.path.join(EVIDENCE, "class_diagram.png"))
    shown = [name for name, info in collected.items() if not info["error"]]
    print(f"{len(shown)} classes and {len(collected) - len(shown) - 1} error classes (children of BasketSystemError) "
          f"written to "
          f"{EVIDENCE}/class_diagram.mmd and {EVIDENCE}/class_diagram.png")
