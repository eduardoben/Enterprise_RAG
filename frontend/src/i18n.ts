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
      "sidebar_upload": "Upload Documents",
      "sidebar_language": "Language",
      "sidebar_active_scenario": "Active Scenario",
      "sidebar_knowledge_base": "Knowledge Base",
      "sidebar_processed_docs": "Processed Documents & Status",
      "sidebar_digest_docs": "Digest Documents",
      "sidebar_processing_embedding": "Processing & Embedding...",
      "sidebar_take_minutes": "This may take a few minutes...",
      "sidebar_no_docs": "No documents in knowledge base",
      "sidebar_contract_negotiator": "Contract Negotiator",
      "sidebar_new_button": "New",
      "status_ingested": "Ingested",
      "status_processing": "Processing",
      "status_error": "Error",
      "status_pending": "Pending"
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
      "sidebar_upload": "Subir Documentos",
      "sidebar_language": "Idioma",
      "sidebar_active_scenario": "Escenario Activo",
      "sidebar_knowledge_base": "Base de Conocimiento",
      "sidebar_processed_docs": "Documentos Procesados y Estado",
      "sidebar_digest_docs": "Procesar Documentos",
      "sidebar_processing_embedding": "Procesando e Integrando...",
      "sidebar_take_minutes": "Esto puede tardar unos minutos...",
      "sidebar_no_docs": "No hay documentos en la base de conocimiento",
      "sidebar_contract_negotiator": "Negociador de Contratos",
      "sidebar_new_button": "Nuevo",
      "status_ingested": "Ingerido",
      "status_processing": "Procesando",
      "status_error": "Error",
      "status_pending": "Pendiente"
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
