import sys
import yaml
import re
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QMessageBox,
    QWidget, QListWidget, QListWidgetItem, QSplitter
)
from PySide6.QtCore import Qt, QSize
import qasync

from ui.core.brand import BrandColors
from ui.widgets.components import StyledLineEdit, StyledTextEdit, StyledButton
from utils.logger import Logger
from utils.obsidian_client import ObsidianClient

class DeepLoreAutoSuggestDialog(QDialog):
    def __init__(self, suggestions: list, config_manager, parent=None):
        super().__init__(parent)
        self.suggestions = suggestions  # List of dicts: [{"title": ..., "keys": [...], "content": ...}]
        self.config_manager = config_manager
        self.current_index = -1
        
        self.setWindowTitle("DeepLore - Auto-Suggest Lore entries")
        self.setModal(True)
        self.resize(850, 680)
        self.setMinimumSize(700, 580)
        self.setStyleSheet(f"background-color: {BrandColors.WINDOW_BG};")
        
        # Main layout
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(24, 24, 24, 24)
        main_layout.setSpacing(16)
        
        # Header title
        title_label = QLabel("DeepLore: Suggested Lore Entries")
        title_label.setStyleSheet(f"""
            font-size: {BrandColors.FONT_SIZE_TITLE};
            font-weight: 800;
            color: {BrandColors.TEXT_PRIMARY};
            background-color: transparent;
        """)
        main_layout.addWidget(title_label)

        description_label = QLabel("Select and review entries suggested by the assistant based on the latest conversation turns.")
        description_label.setStyleSheet(f"color: {BrandColors.TEXT_SECONDARY}; font-size: {BrandColors.FONT_SIZE_REGULAR};")
        main_layout.addWidget(description_label)
        
        # Splitter for left list and right edit pane
        splitter = QSplitter(Qt.Horizontal)
        splitter.setStyleSheet(f"QSplitter::handle {{ background-color: {BrandColors.INPUT_BORDER}; }}")
        
        # Left Panel (List Widget)
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        
        list_label = QLabel("Suggested Entries:")
        list_label.setStyleSheet(f"color: {BrandColors.TEXT_SECONDARY}; font-weight: 600; font-size: {BrandColors.FONT_SIZE_SMALL};")
        left_layout.addWidget(list_label)
        
        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet(f"""
            QListWidget {{
                background-color: {BrandColors.CARD_BG};
                border: 1px solid {BrandColors.INPUT_BORDER};
                border-radius: 6px;
                color: {BrandColors.TEXT_PRIMARY};
            }}
            QListWidget::item {{
                padding: 10px;
                border-bottom: 1px solid {BrandColors.INPUT_BORDER};
            }}
            QListWidget::item:selected {{
                background-color: {BrandColors.ACCENT};
                color: {BrandColors.TEXT_PRIMARY};
            }}
        """)
        self.list_widget.currentRowChanged.connect(self._on_row_changed)
        
        # Populate List
        for index, item in enumerate(self.suggestions):
            list_item = QListWidgetItem(item.get("title", f"Suggestion {index + 1}"))
            list_item.setFlags(list_item.flags() | Qt.ItemIsUserCheckable)
            list_item.setCheckState(Qt.Checked)
            self.list_widget.addItem(list_item)
            
        left_layout.addWidget(self.list_widget)
        splitter.addWidget(left_widget)
        
        # Right Panel (Edit Panel)
        right_widget = QWidget()
        self.right_layout = QVBoxLayout(right_widget)
        self.right_layout.setContentsMargins(0, 0, 0, 0)
        self.right_layout.setSpacing(12)
        
        # Form field - Title
        title_sec_layout = QVBoxLayout()
        title_sec_layout.setSpacing(6)
        title_sec_label = QLabel("Note Title (e.g. Characters/Elysia.md)")
        title_sec_label.setStyleSheet(f"color: {BrandColors.TEXT_SECONDARY}; font-weight: 600; font-size: {BrandColors.FONT_SIZE_SMALL};")
        self.title_input = StyledLineEdit()
        self.title_input.textChanged.connect(self._on_title_edited)
        title_sec_layout.addWidget(title_sec_label)
        title_sec_layout.addWidget(self.title_input)
        self.right_layout.addLayout(title_sec_layout)
        
        # Form field - Keys
        keys_sec_layout = QVBoxLayout()
        keys_sec_layout.setSpacing(6)
        keys_sec_label = QLabel("Trigger Keys (comma-separated)")
        keys_sec_label.setStyleSheet(f"color: {BrandColors.TEXT_SECONDARY}; font-weight: 600; font-size: {BrandColors.FONT_SIZE_SMALL};")
        self.keys_input = StyledLineEdit()
        self.keys_input.textChanged.connect(self._on_keys_edited)
        keys_sec_layout.addWidget(keys_sec_label)
        keys_sec_layout.addWidget(self.keys_input)
        self.right_layout.addLayout(keys_sec_layout)
        
        # Form field - Content
        content_sec_layout = QVBoxLayout()
        content_sec_layout.setSpacing(6)
        content_sec_label = QLabel("Note Markdown & Frontmatter")
        content_sec_label.setStyleSheet(f"color: {BrandColors.TEXT_SECONDARY}; font-weight: 600; font-size: {BrandColors.FONT_SIZE_SMALL};")
        self.content_input = StyledTextEdit()
        self.content_input.textChanged.connect(self._on_content_edited)
        self.content_input.setFixedHeight(260)
        content_sec_layout.addWidget(content_sec_label)
        content_sec_layout.addWidget(self.content_input)
        self.right_layout.addLayout(content_sec_layout)
        
        splitter.addWidget(right_widget)
        
        # Adjust Splitter Sizes (30% list, 70% edit pane)
        splitter.setSizes([250, 550])
        main_layout.addWidget(splitter)
        
        # Select first item
        if self.suggestions:
            self.list_widget.setCurrentRow(0)
            
        # Action Buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)
        
        self.discard_btn = StyledButton("Cancel")
        self.discard_btn.clicked.connect(self.reject)
        
        self.save_btn = StyledButton("Save Checked Suggestions")
        self.save_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {BrandColors.ACCENT};
                color: {BrandColors.TEXT_PRIMARY};
                border: none;
                padding: 10px 18px;
                border-radius: 6px;
                font-weight: 700;
                font-size: {BrandColors.FONT_SIZE_REGULAR};
            }}
            QPushButton:hover {{
                background-color: #2563eb;
            }}
            QPushButton:pressed {{
                background-color: #1d4ed8;
            }}
            QPushButton:disabled {{
                background-color: {BrandColors.INPUT_BORDER};
                color: {BrandColors.TEXT_DISABLED};
            }}
        """)
        self.save_btn.clicked.connect(self._save_checked_notes)
        
        btn_layout.addWidget(self.discard_btn)
        btn_layout.addWidget(self.save_btn)
        
        main_layout.addLayout(btn_layout)

    def _on_row_changed(self, index: int):
        if index < 0 or index >= len(self.suggestions):
            self.current_index = -1
            return
            
        # Temporarily block signals to avoid edit cycles on load
        self.title_input.blockSignals(True)
        self.keys_input.blockSignals(True)
        self.content_input.blockSignals(True)
        
        self.current_index = index
        item = self.suggestions[index]
        
        self.title_input.setText(item.get("title", ""))
        self.keys_input.setText(", ".join(item.get("keys", [])))
        self.content_input.setPlainText(item.get("content", ""))
        
        self.title_input.blockSignals(False)
        self.keys_input.blockSignals(False)
        self.content_input.blockSignals(False)

    def _on_title_edited(self, text: str):
        if self.current_index != -1:
            self.suggestions[self.current_index]["title"] = text.strip()
            # Update list widget item text too
            list_item = self.list_widget.item(self.current_index)
            if list_item:
                list_item.setText(text.strip())

    def _on_keys_edited(self, text: str):
        if self.current_index != -1:
            keys = [k.strip() for k in text.split(",") if k.strip()]
            self.suggestions[self.current_index]["keys"] = keys

    def _on_content_edited(self):
        if self.current_index != -1:
            self.suggestions[self.current_index]["content"] = self.content_input.toPlainText()

    @qasync.asyncSlot()
    async def _save_checked_notes(self):
        # Gather all checked indices
        checked_indices = []
        for i in range(self.list_widget.count()):
            if self.list_widget.item(i).checkState() == Qt.Checked:
                checked_indices.append(i)
                
        if not checked_indices:
            QMessageBox.warning(self, "Validation Error", "No suggestions selected. Please check at least one entry.")
            return

        self.save_btn.setEnabled(False)
        self.discard_btn.setEnabled(False)
        self.save_btn.setText("Saving Selected...")
        
        # Get connection details
        host = str(self.config_manager.get_setting("deeplore", "obsidian_host") or "127.0.0.1")
        port = int(self.config_manager.get_setting("deeplore", "obsidian_port") or 27123)
        api_key = str(self.config_manager.get_setting("deeplore", "obsidian_api_key") or "")
        use_https = bool(self.config_manager.get_setting("deeplore", "obsidian_https"))

        saved_count = 0
        failed_notes = []

        for idx in checked_indices:
            item = self.suggestions[idx]
            note_title = item.get("title", "").strip()
            edited_keys = item.get("keys", [])
            note_content = item.get("content", "")

            if not note_title:
                failed_notes.append(f"Row {idx+1}: Empty Title")
                continue

            filename = note_title
            if not filename.lower().endswith(".md"):
                filename += ".md"

            # Parse frontmatter and update keys
            frontmatter_match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", note_content, re.DOTALL)
            if frontmatter_match:
                yaml_content = frontmatter_match.group(1)
                body_content = frontmatter_match.group(2)
                try:
                    fm_data = yaml.safe_load(yaml_content) or {}
                except Exception:
                    fm_data = {}
            else:
                fm_data = {}
                body_content = note_content

            fm_data["keys"] = edited_keys
            if "tags" not in fm_data:
                fm_data["tags"] = ["lorebook"]
            if "priority" not in fm_data:
                fm_data["priority"] = 50

            from utils.vault_scanner import VaultScanner
            body_content = re.sub(r"%%deeplore-exclude%%[\s\S]*?%%/deeplore-exclude%%", "", body_content)
            body_content = VaultScanner.strip_obsidian_syntax(body_content)

            try:
                new_yaml = yaml.dump(fm_data, default_flow_style=False).strip()
                final_note_text = f"---\n{new_yaml}\n---\n\n{body_content.strip()}"
            except Exception as e:
                Logger.warning(f"[Auto-Suggest Dialog] Frontmatter serialization failed: {e}")
                final_note_text = note_content

            try:
                res = await ObsidianClient.write_note(
                    host=host,
                    port=port,
                    api_key=api_key,
                    filename=filename,
                    content=final_note_text,
                    use_https=use_https
                )
                if res.get("ok"):
                    saved_count += 1
                else:
                    failed_notes.append(f"'{filename}': {res.get('error')}")
            except Exception as e:
                failed_notes.append(f"'{filename}': {e}")

        if saved_count > 0:
            QMessageBox.information(
                self, 
                "Success", 
                f"Successfully saved {saved_count} note(s) to Obsidian."
            )
            
        if failed_notes:
            failed_str = "\n".join(failed_notes)
            QMessageBox.warning(
                self, 
                "Some Saves Failed", 
                f"Failed to save the following notes:\n\n{failed_str}"
            )
            
        self.accept()
