# Project origins and contributions

Urban Pulse was initiated by Phạm Đình Nghị, a high-school student in Ho Chi Minh City. The original question grew out of the student's interest in heat, air quality and the urban environment. The early prototype used Python, FastAPI, SQLite and Streamlit; its original dataset is kept separate because its provenance is not verified.

The building-adaptation module grew from two student-led activities and observations:

- **Green City (September–November 2026):** alternative street layouts and pedestrian routes in Ho Chi Minh City without widening existing roads.
- **Flooding on Đào Trí Street:** For twelve years, Phạm Đình Nghị has passed Đào Trí Street on his way to school in Ho Chi Minh City. Seeing the street flood led him to ask how families could keep water out without making it harder to enter their homes.

The flood module explores one part of that question. With the ceiling and water level fixed, every centimetre added to the floor height gains a centimetre of clearance above the water and costs a centimetre of headroom. The values are illustrative and do not represent measurements taken on Đào Trí Street.

The student established the research direction, project scope and questions and performed local validation. AI assistance was used to implement, review, test, document and polish later versions. The repository history records the software changes; no assertion is made that the complete codebase was independently hand-written without assistance.

## Evidence that can be discussed in an interview

- The original prototype's architecture and why a SQLite cache is useful.
- Why values returned for four nearby locations may come from the same model grid.
- The distinction between model output, a local measurement, and an illustrative assumption.
- How changing floor elevation or sill height affects the entrance margin, and how raising the floor changes available headroom.
- The student's actual sketches, notes, school project work and local test outputs, if retained and authorized for sharing.

Keep the initial files and dated work as authentic supporting evidence. Do not reconstruct missing earlier work or alter commit history to misstate authorship. The public package excludes private source records, machine-specific logs and credentials.
