import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bot, X, Send, AlertTriangle, ArrowRight, ShieldAlert } from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { apiRequest } from '../../lib/api';

interface ChatEntry {
  role: 'user' | 'assistant';
  text: string;
  refused?: boolean;
  erBanner?: string | null;
  suggestedRoute?: string | null;
}

export function MedthAIWidget() {
  const { language, t } = useApp();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState<ChatEntry[]>([
    {
      role: 'assistant',
      text:
        language === 'hi'
          ? 'नमस्ते! मैं MEDth AI हूं — आपका बहुभाषी नेविगेशन सहायक। पूछें: "मेरी MRI रिपोर्ट कहां है?" या "सहमति कैसे रद्द करें?"'
          : language === 'bn'
            ? 'নমস্কার! আমি MEDth AI — আপনার বহুভাষিক নেভিগেশন সহায়ক। জিজ্ঞাসা করুন: "আমার MRI রিপোর্ট কোথায়?"'
            : 'Hello! I am MEDth AI, your multilingual navigation assistant. Ask me how to find MRI reports, revoke consent, track missed doses, or order medicines.',
    },
  ]);

  async function sendMessage(e: React.FormEvent) {
    e.preventDefault();
    const msg = input.trim();
    if (!msg || loading) return;
    setMessages((prev) => [...prev, { role: 'user', text: msg }]);
    setInput('');
    setLoading(true);
    try {
      const res = await apiRequest('/ai/navigate', {
        method: 'POST',
        body: JSON.stringify({ message: msg, language }),
      });
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: res.reply,
          refused: res.refused_clinical_query,
          erBanner: res.er_banner,
          suggestedRoute: res.suggested_route,
        },
      ]);
    } catch {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: 'Unable to reach MEDth AI service right now. Please try again.' },
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="fixed bottom-5 right-5 z-40">
      {!open ? (
        <button
          onClick={() => setOpen(true)}
          aria-label="Open MEDth AI navigation assistant"
          className="flex items-center gap-2 rounded-full bg-[#17365D] hover:bg-[#1e467a] text-white px-4 py-3 shadow-lg border border-[#3978B8]/40 transition-colors"
        >
          <Bot className="w-5 h-5 text-[#22D3EE]" />
          <span className="text-sm font-semibold">MEDth AI</span>
        </button>
      ) : (
        <div className="w-[360px] max-w-[calc(100vw-2rem)] h-[500px] medth-card shadow-2xl flex flex-col overflow-hidden">
          <div className="bg-[#17365D] text-white px-4 py-3 flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <Bot className="w-5 h-5 text-[#22D3EE]" />
              <div>
                <p className="text-sm font-semibold leading-tight">{t('ai_title')}</p>
                <p className="text-[11px] text-blue-200">{t('ai_subtitle')}</p>
              </div>
            </div>
            <button onClick={() => setOpen(false)} className="text-blue-200 hover:text-white" aria-label="Close">
              <X className="w-5 h-5" />
            </button>
          </div>

          <div className="bg-amber-50 dark:bg-amber-950/50 border-b border-amber-200 dark:border-amber-800 px-3 py-2 flex items-start gap-2 text-[11px] text-amber-900 dark:text-amber-200">
            <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5 text-amber-600" />
            <span>{t('ai_disclaimer')}</span>
          </div>

          <div className="flex-1 overflow-y-auto p-3 space-y-3 bg-slate-50 dark:bg-slate-950/60">
            {messages.map((m, idx) => (
              <div key={idx} className={`flex flex-col ${m.role === 'user' ? 'items-end' : 'items-start'}`}>
                {m.erBanner && (
                  <div className="mb-2 w-full rounded-lg bg-red-600 text-white p-2.5 text-xs flex items-start gap-2">
                    <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                    <span>{m.erBanner}</span>
                  </div>
                )}
                <div
                  className={`rounded-xl px-3 py-2 text-xs leading-relaxed max-w-[88%] ${
                    m.role === 'user'
                      ? 'bg-[#3978B8] text-white'
                      : m.refused
                        ? 'bg-red-50 dark:bg-red-950/60 border border-red-200 dark:border-red-800 text-red-900 dark:text-red-200'
                        : 'bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-slate-800 dark:text-slate-100'
                  }`}
                >
                  {m.text.replace(/\*\*/g, '')}
                </div>
                {m.suggestedRoute && (
                  <button
                    onClick={() => {
                      navigate(m.suggestedRoute!);
                      setOpen(false);
                    }}
                    className="mt-1 inline-flex items-center gap-1 text-[11px] font-medium text-[#159C91] hover:underline"
                  >
                    Open {m.suggestedRoute} <ArrowRight className="w-3 h-3" />
                  </button>
                )}
              </div>
            ))}
            {loading && <div className="text-xs text-slate-400">Thinking...</div>}
          </div>

          <form onSubmit={sendMessage} className="p-2.5 border-t border-slate-200 dark:border-slate-800 flex gap-2 bg-white dark:bg-slate-900">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={t('ai_placeholder')}
              className="medth-input text-xs py-1.5"
            />
            <button type="submit" disabled={loading} className="medth-btn-primary px-3 py-1.5" aria-label="Send">
              <Send className="w-4 h-4" />
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
