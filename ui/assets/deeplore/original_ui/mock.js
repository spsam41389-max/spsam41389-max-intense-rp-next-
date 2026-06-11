export const extension_prompts = {};
export const chat = [];
export const chat_metadata = {};
export const messageFormatting = () => {};
export const saveMetadata = () => {};
export const saveChatConditional = () => {};
export const updateViewMessageIds = () => {};
export const saveReply = () => {};
export const setSendButtonState = () => {};
export const activateSendButtons = () => {};
export const deactivateSendButtons = () => {};
export const setExtensionPrompt = (tag, text, position, depth, allowWIScan, role) => {
    extension_prompts[tag] = { text, position, depth, allowWIScan, role };
};
export const getContext = () => ({ characters: [], chat: [] });
window.SillyTavern = { getContext };

class EventSource {
    constructor() { this.listeners = {}; }
    on(event, handler) { this.listeners[event] = this.listeners[event] || []; this.listeners[event].push(handler); }
    once(event, handler) { this.on(event, (...args) => { handler(...args); this.removeListener(event, handler); }); }
    removeListener(event, handler) { if (this.listeners[event]) this.listeners[event] = this.listeners[event].filter(h => h !== handler); }
    emit(event, ...args) { if (this.listeners[event]) this.listeners[event].forEach(h => h(...args)); }
}
export const eventSource = new EventSource();
export const event_types = { GENERATION_STOPPED: 'GENERATION_STOPPED', CHAT_CHANGED: 'CHAT_CHANGED', STREAM_TOKEN_RECEIVED: 'STREAM_TOKEN_RECEIVED', GENERATION_ENDED: 'GENERATION_ENDED', APP_READY: 'APP_READY' };

export const renderExtensionTemplateAsync = async (templateName, context) => {
    try {
        const response = await fetch(templateName);
        let html = await response.text();
        return html;
    } catch (e) {
        return "";
    }
};
export const saveMetadataDebounced = () => {};

export const promptManager = null;

window.extension_settings = window.extension_settings || {};
export const saveSettingsDebounced = () => {
    localStorage.setItem('deeplore_mock_settings', JSON.stringify(window.extension_settings));
};

try {
    const saved = localStorage.getItem('deeplore_mock_settings');
    if (saved) window.extension_settings = JSON.parse(saved);
} catch (e) {}

// A few UI mocks that ST extensions expect to exist
if (!window.toastr) {
    window.toastr = {
        success: (msg) => console.log('Toastr success:', msg),
        info: (msg) => console.log('Toastr info:', msg),
        warning: (msg) => console.warn('Toastr warning:', msg),
        error: (msg) => console.error('Toastr error:', msg),
    };
}
