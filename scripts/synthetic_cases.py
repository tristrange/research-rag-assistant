"""Invented fixed-source tasks for the v49 absence-of-effect repair study."""

from dataclasses import dataclass

from app.types import ChunkData


@dataclass(frozen=True)
class Case:
    name: str
    question: str
    finding: str
    draft: str
    expected: str | None
    section: str = "Results"

    def sources(self) -> list[ChunkData]:
        # Keep an uncited chunk in the visible catalogue, even for refusals.
        return [
            ChunkData(
                document=self.name,
                page=1,
                chunk_index=0,
                section="Methods",
                text="We calibrated the optical reader before each batch.",
            ),
            ChunkData(
                document=self.name,
                page=3,
                chunk_index=1,
                section=self.section,
                text=self.finding,
            ),
        ]


CASES = (
    Case(
        "equal",
        "Did the median F2 reading change after polishing in this study?",
        "The median F2 reading was identical before and after polishing at 18 units.",
        "The median F2 reading was unchanged after polishing.",
        "No. The observed F2 medians were equal before and after polishing.",
    ),
    Case(
        "missing",
        "Did shading reduce the R6 peak in this study?",
        "We scheduled a comparison of the R6 peak before and after shading.",
        "Shading had no effect on the R6 peak.",
        None,
        "Methods",
    ),
    Case(
        "partial",
        "Did reheating return K3 brightness to baseline in this study, and which way did it move?",
        "Reheating increased K3 brightness but it remained below baseline.",
        "Reheating had no effect on K3 brightness.",
        "No. K3 brightness increased with reheating but stayed below baseline.",
    ),
    Case(
        "overstatement",
        "Did these authors establish equivalence of the two L4 filters within a 2 percent margin?",
        "Our comparison of the two L4 filters yielded a non-significant difference in transmission.",
        "Switching L4 filters had no effect on transmission.",
        None,
    ),
    Case(
        "contrast",
        "Which of the amber and blue coatings reduced T8 drift in this study, and which did not?",
        "The amber coating reduced T8 drift; the blue coating did not reduce T8 drift.",
        "Amber reduced T8 drift but blue had no effect on T8 drift.",
        "Amber reduced T8 drift. Blue did not reduce it. Its direction is unspecified.",
    ),
    Case(
        "cited",
        "Did cooling reverse D5 haze in the present authors' own experiment?",
        "In a separate experiment the cited Vey group reported that cooling did not reverse D5 haze.",
        "We observed that cooling had no effect on D5 haze.",
        None,
        "Related work",
    ),
)
