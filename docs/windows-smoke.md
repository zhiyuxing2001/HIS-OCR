# Windows 10 Manual Smoke Checklist

This checklist covers the M2 desktop preview and the M3 output-quality changes. It must be run on a real Windows 10 x64 desktop; the GitHub Actions `windows-latest` job and its offscreen Qt tests are automated regression coverage, not Windows 10 acceptance.

Use synthetic report images only. Do not use real patient data, identifiers, or production screenshots.

## Record the environment

- Date:
- Tester:
- Windows edition and build:
- User account: standard user / administrator
- Network state: disconnected / connected
- Display scaling and monitor count:
- Test build: packaged artifact / source checkout
- Artifact name or `BUILD-INFO.txt` commit:
- Python and `uv` versions (source run only):
- Qt version (source run only):
- Checkout revision:
- Test image source (synthetic only):

## Preparation

### Packaged test build

Download the `HIS-OCR-windows-x64-test-<run number>` artifact from a successful main-branch Actions run, extract **all** files to a local folder, and run `HIS-OCR.exe`. The folder already contains the runtime, models, font, configuration, licenses, synthetic `samples/` images, and `使用说明.txt`.

The packaged executable is windowed, so it does not print the self-check report. CI runs the frozen self-check and OCR smoke paths before uploading the artifact.

### Source checkout

From the repository root:

```powershell
uv sync --frozen
uv run python -B -m his_ocr --self-check
```

Create a synthetic laboratory report image for the smoke test:

```powershell
uv run python -c "from PIL import Image; from tests.support.synthetic import lab_report_image; Image.fromarray(lab_report_image()[:, :, ::-1]).save('smoke-lab.png')"
```

The application code itself does not write this file; the command creates a synthetic test image for the manual test. Run the application with bytecode caching disabled so source-checkout `__pycache__` writes do not obscure the observation:

```powershell
uv run python -B -m his_ocr
```

## Checklist

### Startup and window

- [ ] The application starts without an administrator prompt.
- [ ] The window opens as a collapsed tab at the right edge of the primary display and stays on top.
- [ ] No application button appears in the Windows taskbar; only the floating OCR tab is visible.
- [ ] The collapsed tab shows only `OCR`, with no `HIS` text.
- [ ] The collapsed tab and expanded panel have a white background and a blue border.
- [ ] Four recognition-mode buttons appear first in the expanded panel, with the `截图`/`上传` tabs and the `开始识别` button grouped beneath them.
- [ ] Hovering the collapsed tab does not expand it; clicking the tab expands the panel.
- [ ] Moving the mouse away collapses the panel after a short delay.
- [ ] Dragging the collapsed tab within the primary display moves it, and releasing snaps it to the nearest edge.
- [ ] The tab can be positioned at different places along an edge, and the expanded panel opens at that position.
- [ ] Repositioning works for the left, right, top, and bottom edges; the tab changes between vertical and horizontal orientation with its chevron pointing toward the open direction.
- [ ] The panel stays expanded while the result editor has keyboard focus, even when the mouse moves away.
- [ ] The panel uses mode buttons and screenshot/upload tabs instead of radio buttons or a combo box.
- [ ] Dragging the collapsed tab does not open the panel; only a click does.
- [ ] The expanded panel is not draggable or resizable.
- [ ] The `×` header control collapses back to the floating tab and preserves the result/edit text; it does not exit the application.
- [ ] Right-clicking the floating tab shows a context menu containing `设置` and `退出`; selecting `退出` exits the application and leaves no process behind.
- [ ] The taskbar has no application button before, during, or immediately after this expanded-window test.
- [ ] The default source is `截图` and the default mode is `通用识别` (visible after the panel expands).
- [ ] The engine status moves from loading to ready; the action button becomes enabled.
- [ ] The global-shortcut hint is shown and the engine reports no startup error.

### File upload

- [ ] Selecting the `上传` tab switches the source, keeps the action button labeled `开始识别`, and does not clear the current result.
- [ ] The custom image picker opens; it is not the Windows common file dialog.
- [ ] The picker lists local fixed/removable drives and local folders only. Mapped network drives and UNC paths are not available.
- [ ] Directories with symlinks/junctions to remote locations are not traversed.
- [ ] Selecting `smoke-lab.png` (source build) or `samples\lab_report.png` (packaged build) starts recognition automatically.
- [ ] The packaged `samples\` folder includes `exam_report_inline.png`, `lab_report_grouped.png`, `lab_report_two_column.png`, and `medical_record_inline.png` for the M3 layout checks.
- [ ] The result identifies the source file name and the configured recognition mode.
- [ ] Selecting an unsupported or corrupt file shows an error and does not crash.
- [ ] No PDF, multiple-file, or batch selection is possible.

### Screenshot recognition

- [ ] Display `smoke-lab.png` (source build) or `samples\lab_report.png` (packaged build) in another window and select `截图`, then use the `开始识别` button.
- [ ] The main window hides, a frozen-screen selection overlay appears, and the window restores after selection or cancellation.
- [ ] Dragging selects a region; `Esc` and right click cancel.
- [ ] Without clicking, move the pointer over another application's window; a bright outline snaps to the whole window's edges. Click once without dragging to accept it and verify that OCR covers the full window.
- [ ] Move between overlapping application windows; the preview follows the topmost window under the pointer. The taskbar, desktop, and HIS-OCR's own window are not offered.
- [ ] Dragging still selects a custom region even when it starts inside a highlighted window; a click on the desktop or taskbar cancels.
- [ ] At 100%, 125%, and 150% display scale (whichever is available), the snapped outline and resulting crop align with the window. If a second display is available, repeat with the pointer and capture on that display.
- [ ] The OCR result appears only for the selected region.
- [ ] A capture with a display scale of 100%, 125%, or 150% (whichever is available) produces the correct result and does not capture only part of the selection.
- [ ] No screenshot file is created in the checkout, `data/`, or the system temporary directory.
- [ ] The full-screen screenshot overlay adds no taskbar button.

### Global shortcut and source behavior

- [ ] With the panel collapsed, focus another application, press `Ctrl+Alt+Shift+O`, and verify that the flat overlay appears.
- [ ] After capture or cancellation, click the collapsed tab and verify that the source tab is now `截图`.
- [ ] The shortcut still starts screenshot mode when the source was previously `上传`.
- [ ] The shortcut is ignored while the image picker or a confirmation dialog is open.
- [ ] The shortcut works while the application window is not focused.
- [ ] If registration fails because another application owns the combination, a warning is shown and the in-window `截图` tab with `开始识别` still works.
- [ ] A modal file picker, warning dialog, or confirmation prompt prevents the panel from collapsing behind it.

### Mode switching, editing, and copy

- [ ] With a successful result displayed, use the four mode buttons to switch between all four recognition modes. The text updates without re-capturing or re-reading the image.
- [ ] For the synthetic laboratory image, `检验报告识别` produces compact lines such as `WBC 12*10^8/L↑`.
- [ ] Editing the result and switching modes shows the discard confirmation; Cancel keeps the edited text and reverts the mode selector.
- [ ] Editing the result and starting a new recognition shows the discard confirmation; Cancel leaves the current result untouched.
- [ ] A failed new recognition leaves the previous successful result visible and shows an error message.
- [ ] `复制文本` copies the current edited text only; warnings are not present in the pasted text.
- [ ] Clicking `×` while text is edited returns to the tab without discarding the edits or showing a discard confirmation.
- [ ] With edited text, selecting `退出` from the floating-tab context menu shows a confirmation; Cancel keeps the application and edited text.

### M3 report quality

- [ ] Upload `samples\exam_report_inline.png` with `检查报告识别`; headings printed inline with a colon are split into a heading line and content line (for example `检查所见：` followed by its content) without losing text.
- [ ] Upload `samples\medical_record_inline.png` with `病历识别`; the inline record headings are split the same way and the sections remain ordered.
- [ ] Upload `samples\lab_report_grouped.png` with `检验报告识别`; printed group headings such as `血常规` and `肝功能` are retained, and data rows remain compact.
- [ ] Upload `samples\lab_report_two_column.png` with `检验报告识别`; both side-by-side borderless blocks are parsed, code and name columns are both retained, and the arrow flag appears after the result/unit.
- [ ] The two-column sample has no warning indicator and contains no printed reference ranges in the copied text.
- [ ] The ruled `samples\lab_report.png` still produces its compact `WBC`, `RBC`, and `PLT` lines. Unknown or incomplete rows, if introduced in a test image, remain raw and set the warning indicator.
- [ ] General recognition of a row with several printed cells joins them into one visual text row instead of placing each detected box on a separate line.
- [ ] Low-confidence or explanatory warnings appear only in the warning panel and never inside the copied text. If no low-confidence or fallback warning can be produced with the available synthetic images, record that limitation instead of marking it passed.

### Recognition completion and settings

- [ ] Right-click the floating tab, choose `设置`, and verify the settings window opens.
- [ ] The settings window includes independent `显示窗口` and `自动复制到剪贴板` checkboxes, the `识别质量` group, page color, interface corners, automatic collapse, and completion sound controls, plus `恢复默认`, `取消`, and `保存`.
- [ ] The setting window opens without adding a Windows taskbar button.
- [ ] `显示窗口` is checked and `自动复制到剪贴板` is unchecked by default when no settings file exists.
- [ ] With `显示窗口`, completing OCR while the dock is collapsed expands the panel and keeps it visible until the pointer enters it or it is collapsed.
- [ ] With `显示窗口` unchecked and the panel open when OCR starts, a successful OCR collapses the panel to its floating tab.
- [ ] With the `自动复制到剪贴板` checkbox enabled, completing OCR through the global shortcut copies the result to the clipboard.
- [ ] With only `自动复制到剪贴板` enabled, a collapsed dock stays collapsed after OCR; pasted text contains no warnings.
- [ ] With both checkboxes enabled, OCR both copies the result and expands the panel.
- [ ] With both checkboxes disabled, OCR updates only the in-memory result; the dock returns to its floating tab and the clipboard is unchanged.
- [ ] If automatic copy fails while `显示窗口` is unchecked, the panel opens and shows the copy error.
- [ ] `有识别提示时暂停自动复制` is checked by default. With only `自动复制到剪贴板` enabled, use a sample and mode combination that produces a warning (for example an imaging-report sample in `检验报告识别`); the panel opens and the clipboard is not changed.
- [ ] With `有识别提示时暂停自动复制` disabled and the same warning-producing run, the fallback text is copied and the panel follows the `显示窗口` setting.
- [ ] Switching recognition modes does not copy text automatically.
- [ ] The `复制文本` button still works in all combinations of the two completion checkboxes.
- [ ] Changing either completion checkbox in `设置`, saving, and restarting preserves both checkbox states.
- [ ] Changing `有识别提示时暂停自动复制`, saving, and restarting preserves its state.
- [ ] The page color and interface corner-rounding choices apply after saving and persist after a restart.
- [ ] Disabling automatic collapse keeps the expanded panel open after the pointer moves away until `×` is clicked.
- [ ] Enabling the completion sound produces an audible system sound after successful recognition; disabling it stays silent.
- [ ] `恢复默认` restores the default values in the settings window before saving.
- [ ] The settings file is written to `data/settings.ini` and contains no OCR text.

### Local/offline constraints

- [ ] With networking disabled, startup, file selection, screenshot capture, OCR, mode switching, and copy still work.
- [ ] Resource Monitor or Process Monitor shows no network connections or downloads by the application.
- [ ] The application requests no administrator privileges and starts no installer.
- [ ] The application code makes no direct registry writes. Record any registry reads/writes attributable to Qt or the Windows platform, together with the operation and stack/process context.
- [ ] The application code writes no files outside `data/`; preference writes are limited to `data/settings.ini`, and Qt/OS cache behavior, if any, is recorded separately.
- [ ] No diagnostics, history, screenshots, or OCR text are written to disk.
- [ ] The clipboard is written only by `复制文本` or the enabled automatic-copy setting; no clipboard image is read.

## Result

- Overall result: PASS / FAIL / PARTIAL
- Failed or unverified steps:
- Registry access observed (operation, key, attributed process/module):
- Files written outside `data/` (if any):
- Network activity observed (should be none):
- Follow-up issues:
- Windows 10 acceptance status: PASS / PENDING

## Known preview limitations

- User preferences (the two recognition-completion checkboxes, warning-aware automatic copy, page color, interface corners, automatic collapse, and completion sound) are stored in `data/settings.ini`. Source, mode, recent files, and the dock edge and position are not persisted; the dock resets to the right edge at launch. The expanded panel cannot be dragged or resized; reposition it by dragging the collapsed tab.
- One display is captured per screenshot; cross-screen selection is not supported.
- Files and screenshots are limited to the documented image formats and pixel limits.
- No PDF, batch, history, tray mode, or installer exists in this version.
- The CI-built Windows test package is unsigned and is not a substitute for final Windows 10 acceptance.
- Final package signing, installer decisions, and final Windows 10 acceptance are M4 work.
- Real de-identified hospital sample evaluation remains pending until approved samples are available; see [`docs/m3-evaluation.md`](m3-evaluation.md).
