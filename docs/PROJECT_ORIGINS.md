# Project origins and contributions

Urban Pulse was initiated by Phạm Đình Nghị, a high-school student in Ho Chi Minh City. The original question grew out of the student's interest in heat, air quality and the urban environment. The early prototype used Python, FastAPI, SQLite and Streamlit; its original dataset is kept separate because its provenance is not verified.

The building-adaptation module grew from two student-led activities and observations:

- **Green City (September–November 2026):** alternative street layouts and pedestrian routes in Ho Chi Minh City without widening existing roads.
- **Entrance geometry:** the problem of a raised street leaving a home below road level, inspired by a reported case on Đặng Thùy Trâm Street. The software explores relative levels and retained clear ceiling height, rather than asserting a real-world design.

The student established the research direction, project scope and questions and performed local validation. AI assistance was used to implement, review, test, document and polish later versions. The repository history records the software changes; no assertion is made that the complete codebase was independently hand-written without assistance.

## Evidence that can be discussed in an interview

- The original prototype's architecture and why a SQLite cache is useful.
- Why values returned for four nearby locations may come from the same model grid.
- The distinction between model output, a local measurement, and an illustrative assumption.
- How changing floor elevation or sill height affects the entrance margin, and how raising the floor changes available headroom.
- The student's actual sketches, notes, school project work and local test outputs, if retained and authorized for sharing.

Keep the initial files and dated work as authentic supporting evidence. Do not reconstruct missing earlier work or alter commit history to misstate authorship. The public package excludes private source records, machine-specific logs and credentials.
