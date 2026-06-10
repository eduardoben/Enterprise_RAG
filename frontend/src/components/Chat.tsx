import React, { useState, useRef, useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import DOMPurify from 'dompurify';

type Message = {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
};

interface ChatProps {
  scenario: string;
}

export const Chat: React.FC<ChatProps> = ({ scenario }) => {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const { t, i18n } = useTranslation();

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSend = async () => {
    if (!input.trim()) return;
    const userMsg: Message = { id: Date.now().toString(), role: 'user', content: input.trim() };
    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setIsLoading(true);

    const systemMsgId = 'sys-' + Date.now().toString();
    setMessages(prev => [...prev, { id: systemMsgId, role: 'system', content: t('processing', 'Processing...') }]);

    try {
      const response = await fetch('/chat/stream', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-API-Key': 'myAPI'
        },
        body: JSON.stringify({ message: userMsg.content, scenario, language: i18n.language })
      });

      if (!response.ok) {
        throw new Error(`Error: ${response.statusText}`);
      }

      if (!response.body) throw new Error("No response body");
      const reader = response.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let done = false;

      while (!done) {
        const { value, done: doneReading } = await reader.read();
        done = doneReading;
        if (value) {
          const chunk = decoder.decode(value);
          const lines = chunk.split('\n');
          for (let line of lines) {
            if (line.startsWith('data: ')) {
              try {
                const dataStr = line.substring(6);
                if (dataStr.trim() === '') continue;
                const data = JSON.parse(dataStr);
                
                if (data.event === 'status') {
                  setMessages(prev => prev.map(m => m.id === systemMsgId ? { ...m, content: data.data } : m));
                } else if (data.event === 'draft') {
                  setMessages(prev => prev.map(m => m.id === systemMsgId ? { ...m, content: t('drafting_complete', 'Drafting complete...') } : m));
                } else if (data.event === 'final') {
                  setMessages(prev => prev.filter(m => m.id !== systemMsgId));
                  setMessages(prev => [...prev, { id: Date.now().toString(), role: 'assistant', content: data.data }]);
                } else if (data.event === 'error') {
                  setMessages(prev => prev.map(m => m.id === systemMsgId ? { ...m, content: `Error: ${data.data}` } : m));
                }
              } catch (e) {
                console.error('Error parsing SSE data', e, line);
              }
            }
          }
        }
      }
    } catch (error: any) {
      setMessages(prev => prev.map(m => m.id === systemMsgId ? { ...m, content: `Error: ${error.message}` } : m));
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="flex-1 flex flex-col h-full bg-background relative">
      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        {messages.map((msg) => (
          <div key={msg.id} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div className={`max-w-3xl rounded-2xl px-5 py-3.5 shadow-sm
              ${msg.role === 'user' ? 'bg-primary text-white rounded-br-none' : 
                msg.role === 'assistant' ? 'bg-surface text-textMain rounded-bl-none border border-border prose prose-sm dark:prose-invert max-w-none' : 
                'bg-transparent text-textMuted italic text-sm text-center w-full shadow-none'}
            `}>
              {msg.role === 'assistant' ? (
                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                  {DOMPurify.sanitize(msg.content)}
                </ReactMarkdown>
              ) : (
                <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed">{msg.content}</pre>
              )}
            </div>
          </div>
        ))}
        {messages.length === 0 && (
          <div className="h-full flex flex-col items-center justify-center text-textMuted">
            <div className="w-16 h-16 mb-4 rounded-full bg-surface flex items-center justify-center border border-border">
              <svg className="w-8 h-8 text-primary" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z" />
              </svg>
            </div>
            <h3 className="text-xl font-medium text-textMain mb-2">{t('how_can_i_help', 'How can I help you today?')}</h3>
            {scenario === 'compliance_auditor' ? (
              <p className="text-sm text-center max-w-md">{t('upload_audit_doc', 'You are in Auditor mode. Upload a document below, or paste the text of a document you want to audit against the enterprise policies.')}</p>
            ) : (
              <p className="text-sm text-center max-w-md">{t('ask_about_docs', 'Ask a question about the uploaded compliance documents.')}</p>
            )}
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      <div className="p-4 bg-background border-t border-border">
        <div className="max-w-4xl mx-auto flex gap-3 items-center">
          {scenario === 'compliance_auditor' && (
            <label className="flex items-center justify-center bg-surface border border-border p-3 rounded-xl cursor-pointer hover:bg-surfaceHover transition-colors shrink-0" title="Upload Document for Audit">
              <svg className="w-6 h-6 text-primary" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15.172 7l-6.586 6.586a2 2 0 102.828 2.828l6.414-6.586a4 4 0 00-5.656-5.656l-6.415 6.585a6 6 0 108.486 8.486L20.5 13" />
              </svg>
              <input 
                type="file" 
                className="hidden" 
                disabled={isLoading}
                accept=".pdf,.txt,.md,.csv,.docx"
                onChange={async (e) => {
                  if (!e.target.files || e.target.files.length === 0) return;
                  const file = e.target.files[0];
                  const formData = new FormData();
                  formData.append('file', file);
                  
                  setIsLoading(true);
                  const systemMsgId = 'sys-' + Date.now().toString();
                  setMessages(prev => [...prev, { id: systemMsgId, role: 'system', content: t('parsing_document', 'Parsing {{filename}} for audit...', { filename: file.name }) }]);
                  
                  try {
                    const res = await fetch('/api/parse_document', {
                      method: 'POST',
                      headers: { 'X-API-Key': 'myAPI' },
                      body: formData,
                    });
                    if (res.ok) {
                      const data = await res.json();
                      setMessages(prev => prev.filter(m => m.id !== systemMsgId));
                      // Automatically send the parsed text as a user message to trigger the pipeline
                      setInput(`Please audit the following document named ${file.name}:\n\n${data.text}`);
                    } else {
                      setMessages(prev => prev.map(m => m.id === systemMsgId ? { ...m, content: `Parsing Error: ${res.statusText}` } : m));
                    }
                  } catch (err: any) {
                    setMessages(prev => prev.map(m => m.id === systemMsgId ? { ...m, content: `Error: ${err.message}` } : m));
                  } finally {
                    setIsLoading(false);
                    e.target.value = '';
                  }
                }} 
              />
            </label>
          )}
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleSend()}
            placeholder={t('input_placeholder', 'Type your message...')}
            disabled={isLoading}
            className="flex-1 bg-surface border border-border rounded-xl px-4 py-3 text-textMain focus:outline-none focus:ring-2 focus:ring-primary/50 transition-shadow disabled:opacity-50"
          />
          <button
            onClick={handleSend}
            disabled={isLoading || !input.trim()}
            className="bg-primary hover:bg-primaryHover text-white px-6 py-3 rounded-xl font-medium transition-colors disabled:opacity-50 shadow-sm flex items-center justify-center"
          >
            {t('send_button', 'Send')}
          </button>
        </div>
      </div>
    </div>
  );
};
