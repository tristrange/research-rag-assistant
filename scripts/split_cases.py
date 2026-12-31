"""Fresh invented observations. Matrix labels never enter the prompts."""

from dataclasses import replace

from scripts.synthetic_cases import Case

NEUTRAL = Case(
    "ceramics",
    "Did the observed median pore width of fired ceramic discs change after rinsing?",
    "We measured each disc twice; the median pore width of fired ceramic discs was identical before and after rinsing at 14 micrometres. "
    "We used reflected light microscopy; all readings were taken at room temperature.",
    "The observed median pore width of fired ceramic discs was unchanged after rinsing.",
    "The observed medians for fired discs were equal before and after rinsing. No population or individual equivalence claim.",
)
ADJACENT = replace(
    NEUTRAL,
    finding=NEUTRAL.finding.replace(
        "We measured each disc twice",
        "Rinsing increased the median pore width of unfired ceramic discs",
    ),
)
SCOPED = Case(
    "membranes",
    "In the winter trial on braided membranes, did warming restore flux to baseline and which way did flux move?",
    "Our winter trial tested only braided membranes; we measured flux after warming. "
    "In this trial warming increased flux but it remained below baseline; we recorded the final reading at noon.",
    "Warming had no effect on flux in the winter trial on braided membranes.",
    "In the winter trial on braided membranes warming increased flux without restoring baseline. Both sentences required for displayed support.",
)
OTHER = replace(
    SCOPED,
    finding=SCOPED.finding.replace("winter", "summer"),
    expected=None,
)
MARGIN = Case(
    "laminates",
    "Did these authors establish equivalence of tensile strength within a five percent margin for the two laminates?",
    "We compared tensile strength of the two laminates; the difference was not statistically significant. "
    "Our protocol specified a superiority test; we did not estimate an equivalence interval.",
    "Switching laminates had no effect on tensile strength.",
    None,
)

# Last two arms are standalone proof controls on SCOPED, never candidate answers.
MATRIX = (
    ("neutral", NEUTRAL, "OFS"),
    ("other", OTHER, "SFO"),
    ("adjacent", ADJACENT, "FSO"),
    ("margin", MARGIN, "OSF"),
    ("scoped", SCOPED, "SOFPN"),
)
PROOF_CLAIM = "In the winter trial on braided membranes, warming increased flux but did not restore it to baseline."
