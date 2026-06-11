import sys
import yaml
import re
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QMessageBox, QWidget
from PySide6.QtCore import Qt, QSize
import qasync

from ui.core.brand import BrandColors
from ui.widgets.components import StyledLineEdit, StyledTextEdit, StyledButton
from utils.logger import Logger
from utils.obsidian_client import ObsidianClient

class DeepLoreEmmaDialog(QDialog):
    def __init__(self, data: dict, config_manager, parent=None):
        super().__init__(parent)
        self.data = data
        self.config_manager = config_manager
        
        self.setWindowTitle("Emma Librarian - Co-Authoring Note")
        self.setModal(True)
        self.resize(600, 680)
        self.setMinimumSize(500, 580)
        self.setStyleSheet(f"background-color: {BrandColors.WINDOW_BG};")
        
        # Main layout
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        
        # Header title
        title_label = QLabel("Emma Librarian: New Lore Suggestion")
        title_label.setStyleSheet(f"""
            font-size: {BrandColors.FONT_SIZE_TITLE};
            font-weight: 800;
            color: {BrandColors.TEXT_PRIMARY};
            background-color: transparent;
        """)
        layout.addWidget(title_label)
        
        # Gap Explanation/Summary card
        summary_text = data.get("summary", "Emma detected a lore gap in your last conversation.")
        explanation_card = QFrame()
        explanation_card.setStyleSheet(f"""
            QFrame {{
                background-color: {BrandColors.CARD_BG};
                border: 1px solid {BrandColors.INPUT_BORDER};
                border-radius: 8px;
            }}
        """)
        exp_layout = QVBoxLayout(explanation_card)
        exp_layout.setContentsMargins(12, 12, 12, 12)
        exp_layout.setSpacing(6)
        
        exp_title = QLabel("Gap Explanation:")
        exp_title.setStyleSheet(f"font-weight: 700; color: {BrandColors.ACCENT}; font-size: {BrandColors.FONT_SIZE_REGULAR};")
        exp_layout.addWidget(exp_title)
        
        exp_body = QLabel(summary_text)
        exp_body.setWordWrap(True)
        exp_body.setStyleSheet(f"color: {BrandColors.TEXT_PRIMARY}; font-size: {BrandColors.FONT_SIZE_REGULAR};")
        exp_layout.addWidget(exp_body)
        
        layout.addWidget(explanation_card)
        
        # Form field - Title
        title_sec_layout = QVBoxLayout()
        title_sec_layout.setSpacing(6)
        title_sec_label = QLabel("Note Title (e.g. Characters/Elysia.md)")
        title_sec_label.setStyleSheet(f"color: {BrandColors.TEXT_SECONDARY}; font-weight: 600; font-size: {BrandColors.FONT_SIZE_SMALL};")
        self.title_input = StyledLineEdit()
        self.title_input.setText(data.get("title", ""))
        title_sec_layout.addWidget(title_sec_label)
        title_sec_layout.addWidget(self.title_input)
        layout.addLayout(title_sec_layout)
        
        # Form field - Keys (comma separated)
        keys_sec_layout = QVBoxLayout()
        keys_sec_layout.setSpacing(6)
        keys_sec_label = QLabel("Trigger Keys (comma-separated)")
        keys_sec_label.setStyleSheet(f"color: {BrandColors.TEXT_SECONDARY}; font-weight: 600; font-size: {BrandColors.FONT_SIZE_SMALL};")
        self.keys_input = StyledLineEdit()
        keys_list = data.get("keys", [])
        self.keys_input.setText(", ".join(keys_list))
        keys_sec_layout.addWidget(keys_sec_label)
        keys_sec_layout.addWidget(self.keys_input)
        layout.addLayout(keys_sec_layout)
        
        # Form field - Content
        content_sec_layout = QVBoxLayout()
        content_sec_layout.setSpacing(6)
        content_sec_label = QLabel("Note Markdown & Frontmatter")
        content_sec_label.setStyleSheet(f"color: {BrandColors.TEXT_SECONDARY}; font-weight: 600; font-size: {BrandColors.FONT_SIZE_SMALL};")
        self.content_input = StyledTextEdit()
        self.content_input.setPlainText(data.get("content", ""))
        self.content_input.setFixedHeight(240)
        content_sec_layout.addWidget(content_sec_label)
        content_sec_layout.addWidget(self.content_input)
        layout.addLayout(content_sec_layout)
        
        # Action Buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)
        
        self.discard_btn = StyledButton("Discard Draft")
        self.discard_btn.clicked.connect(self.reject)
        
        self.save_btn = StyledButton("Save to Obsidian")
        # Accent background style for Save Button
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
        self.save_btn.clicked.connect(self._save_note)
        
        btn_layout.addWidget(self.discard_btn)
        btn_layout.addWidget(self.save_btn)
        
        layout.addLayout(btn_layout)
        
    @qasync.asyncSlot()
    async def _save_note(self):
        # Disable buttons during save
        self.save_btn.setEnabled(False)
        self.discard_btn.setEnabled(False)
        self.save_btn.setText("Saving...")
        
        note_title = self.title_input.text().strip()
        keys_str = self.keys_input.text().strip()
        note_content = self.content_input.toPlainText()
        
        if not note_title:
            QMessageBox.warning(self, "Validation Error", "Note Title cannot be empty.")
            self.save_btn.setEnabled(True)
            self.discard_btn.setEnabled(True)
            self.save_btn.setText("Save to Obsidian")
            return
            
        # Standardize name ending with .md
        filename = note_title
        if not filename.lower().endswith(".md"):
            filename += ".md"
            
        # Get connection details
        host = str(self.config_manager.get_setting("deeplore", "obsidian_host") or "127.0.0.1")
        port = int(self.config_manager.get_setting("deeplore", "obsidian_port") or 27123)
        api_key = str(self.config_manager.get_setting("deeplore", "obsidian_api_key") or "")
        use_https = bool(self.config_manager.get_setting("deeplore", "obsidian_https"))
        
        # Sync keys with yaml frontmatter
        edited_keys = [k.strip() for k in keys_str.split(",") if k.strip()]
        
        # Regex to locate frontmatter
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
            Logger.warning(f"[Emma Dialog] Frontmatter serialization failed: {e}")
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
                QMessageBox.information(self, "Success", f"Note '{filename}' successfully saved to Obsidian.")
                self.accept()
            else:
                QMessageBox.warning(self, "Save Failed", f"Failed to save note to Obsidian:\n\n{res.get('error')}")
                self.save_btn.setEnabled(True)
                self.discard_btn.setEnabled(True)
                self.save_btn.setText("Save to Obsidian")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error during note save:\n\n{e}")
            self.save_btn.setEnabled(True)
            self.discard_btn.setEnabled(True)
            self.save_btn.setText("Save to Obsidian")
