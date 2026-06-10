import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';

const resources = {
  en: {
    translation: {
      "app_title": "Enterprise RAG",
      "send_button": "Send",
      "input_placeholder": "Type your message...",
      "how_can_i_help": "How can I help you today?",
      "upload_audit_doc": "You are in Auditor mode. Upload a document below, or paste the text of a document you want to audit against the enterprise policies.",
      "ask_about_docs": "Ask a question about the uploaded compliance documents.",
      "processing": "Processing...",
      "drafting_complete": "Drafting complete...",
      "parsing_document": "Parsing {{filename}} for audit...",
      "sidebar_conversational": "Conversational RAG",
      "sidebar_auditor": "Compliance Auditor",
      "sidebar_upload": "Upload Documents"
    }
  },
  es: {
    translation: {
      "app_title": "RAG Empresarial",
      "send_button": "Enviar",
      "input_placeholder": "Escribe tu mensaje...",
      "how_can_i_help": "¿En qué te puedo ayudar hoy?",
      "upload_audit_doc": "Estás en modo Auditor. Sube un documento a continuación o pega el texto de un documento que desees auditar frente a las políticas de la empresa.",
      "ask_about_docs": "Haz una pregunta sobre los documentos de cumplimiento subidos.",
      "processing": "Procesando...",
      "drafting_complete": "Borrador completo...",
      "parsing_document": "Analizando {{filename}} para auditoría...",
      "sidebar_conversational": "RAG Conversacional",
      "sidebar_auditor": "Auditor de Cumplimiento",
      "sidebar_upload": "Subir Documentos"
    }
  }
};

i18n
  .use(initReactI18next)
  .init({
    resources,
    lng: 'en', // default language
    fallbackLng: 'en',
    interpolation: {
      escapeValue: false // react already safes from xss
    }
  });

export default i18n;
