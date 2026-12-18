# Browser drawings

`library.js` owns a separate browser IndexedDB database, `powertest.browser.drawings.v1`.
Files remain immutable local Blobs, with display metadata and an optional ZIP parent/path.
There are no upload, server configuration or instrument requests. Storage belongs to the
current browser origin; clearing browser site data removes its copies. HTTP LAN and a
public origin have separate local libraries.

`createDrawingLibrary()` exposes async `list`, `add(blob, metadata)`, `importFiles(files)`,
`get`, `getBlob`, `getBytes`, and `remove`, plus `close`. `importFiles` returns
`{documents, errors}` so a bad member does not discard other selected files. `remove`
deletes only the selected local copy and its imported descendants. A unique parent/path
key reuses members opened again from the same ZIP. Root imports remain separate copies.

`createArchiveReader({library})` exposes async `list(id, path)` and `open(id, path)`,
plus `cancel` and `dispose`. `list` returns the immediate `{path, entries}` directory;
`open` saves and returns a selected child's normal document descriptor. Nested ZIPs use
the same library and reader. The Worker receives a structured-cloned Blob, reads only
the ZIP tail and central directory for listing, and inflates only an explicitly opened
member. Files are never extracted into filesystem paths.

Ordinary stored/deflated ZIPs, UTF-8, valid Unicode path extra fields and legacy Windows
GB18030 filenames are supported; IBM437 is the malformed-GB18030 fallback. Encrypted,
split/ZIP64 archives, symbolic links, unsupported compression and bad CRC/lengths give
explicit errors. Archive size is at most 256 MiB, member size at most 128 MiB, directory
at most 16 MiB/10,000 entries. Other viewer-specific file limits still apply. Cancel
terminates the owned Worker and rejects pending operations; stale extraction replies
cannot select another document.

`test/drawingArchive.test.js` covers format declarations, missing browser storage,
Chinese names, nested/member extraction, stored and deflated data, directory-only I/O,
CRC and truncation failures, source member identity, child reuse and Worker cleanup.
IndexedDB persistence/reload/cascade deletion require actual browser verification;
the Node mock transport does not establish those browser storage results.

The 2D PCB tools mirror the current view horizontally, rotate it 90 degrees
clockwise, and reset its orientation. In PCB 3D, tapping a component highlights
it and opens its available component fields beside it. Footprints stay selectable
while their models load or are hidden. The eye control hides component models
while leaving the board visible and pauses new STEP conversions until the models
are shown again. Back and front faces receive balanced lighting.

Drawing fullscreen uses the whole screen when the platform supports it, with
the controls layered above the drawing. Web browsers that deny fullscreen use
the full browser viewport. The toolbar retains an exit control.

`pdf.js` provides `createPdfReader(getBytes)`: `info(id)`,
`pageURL(id, zeroBasedPage, width)`, and `dispose`. Its PDF.js display/Worker and
font, CMap, WASM and ICC resources are packaged locally and loaded on demand.
The reader keeps a bounded document/page cache, renders pages into PNG URLs for
the existing document surface, and releases owned resources on disposal.

## Native Altium property editing

The shared CAD editor offers existing component designator/value editing in binary
`.SchDoc` and `.PcbDoc` files; an existing editable PCB description is also available.
It uses a desktop inspector and a compact mobile sheet. It does not move components,
change connections, route traces, add/delete objects, run DRC, or perform project ECO.
Other file formats retain their viewing/conversion behavior.

`cad-edit-session.js` owns immutable original bytes, versioned edit history and save
checkpoints. Writers patch supported native records and preserve unrelated compound
document streams and directory metadata. Unsupported record layouts stay read-only.
Apply, undo and redo reparse real native bytes before updating the viewer. Original
library entries never change; the user saves an edited copy.

`editedExports.js` accepts only bounded native exports bound to a source document and
revision. Web saving acknowledges a new local IndexedDB copy only after transaction
commit; an additional browser download is delivered by the parent frame. Native App
saving acknowledges only the completed system document-provider write. Cancellation,
failure and late acknowledgements cannot clear later edits. In-app navigation guards
drafts and unsaved edits; `editorLifecycle.js` also guards browser refresh/close.

Native compatibility requires real Altium reopen evidence in addition to parser and
container tests. The development audit is `../../../../../audit/sch-pcb-edit-20261023/`.
