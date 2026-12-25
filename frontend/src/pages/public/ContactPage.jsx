import { useState } from 'react';
import { Mail, MapPin, Clock, Send, CheckCircle2 } from 'lucide-react';
import { api } from '../../api/client';
import { useToast } from '../../context/ToastContext';

export default function ContactPage() {
  const toast = useToast();
  const [form, setForm] = useState({ full_name: '', email: '', subject: '', message: '' });
  const [submitting, setSubmitting] = useState(false);
  const [sent, setSent] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await api.post('/public/contact', form);
      setSent(true);
      setForm({ full_name: '', email: '', subject: '', message: '' });
      toast.success('Your message has been sent to the CampusCall team.');
    } catch (err) {
      toast.error(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl px-4 py-14 sm:px-6 lg:px-8">
      <div className="mb-10">
        <p className="text-xs font-bold uppercase tracking-wider text-skyaccent-600">Contact Us</p>
        <h1 className="mt-1 text-3xl font-extrabold tracking-tight text-navy-900">Get in touch</h1>
        <p className="mt-2 text-sm text-slate-600">
          Questions about task moderation, reward partnerships, or your student account? Send us a message.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="space-y-4 lg:col-span-5">
          <div className="card p-5">
            <MapPin className="h-5 w-5 text-skyaccent-600" />
            <h3 className="mt-3 text-sm font-bold text-navy-900">Campus Desk</h3>
            <p className="mt-1 text-sm text-slate-600">
              BRAC University, Kha 224 Bir Uttam Rafiqul Islam Ave, Merul Badda, Dhaka 1212
            </p>
          </div>
          <div className="card p-5">
            <Mail className="h-5 w-5 text-skyaccent-600" />
            <h3 className="mt-3 text-sm font-bold text-navy-900">Email Support</h3>
            <p className="mt-1 text-sm text-slate-600">support@campuscall.bracu.edu</p>
          </div>
          <div className="card p-5">
            <Clock className="h-5 w-5 text-skyaccent-600" />
            <h3 className="mt-3 text-sm font-bold text-navy-900">Moderation Hours</h3>
            <p className="mt-1 text-sm text-slate-600">Sunday – Thursday, 8:30 AM – 8:00 PM BST</p>
          </div>
        </div>

        <div className="card p-6 sm:p-8 lg:col-span-7">
          {sent ? (
            <div className="py-10 text-center">
              <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-campusgreen-50 text-campusgreen-600">
                <CheckCircle2 className="h-8 w-8" />
              </div>
              <h2 className="text-xl font-bold text-navy-900">Message Received!</h2>
              <p className="mt-2 text-sm text-slate-600">
                Thank you for contacting CampusCall. Our team has saved your inquiry and will reply soon.
              </p>
              <button onClick={() => setSent(false)} className="btn-secondary mt-6">
                Send Another Message
              </button>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label className="label-text">Full Name</label>
                  <input
                    required
                    minLength={2}
                    className="input-field"
                    value={form.full_name}
                    onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                    placeholder="Your name"
                  />
                </div>
                <div>
                  <label className="label-text">Email Address</label>
                  <input
                    required
                    type="email"
                    className="input-field"
                    value={form.email}
                    onChange={(e) => setForm({ ...form, email: e.target.value })}
                    placeholder="name@g.bracu.ac.bd"
                  />
                </div>
              </div>
              <div>
                <label className="label-text">Subject</label>
                <input
                  required
                  minLength={3}
                  className="input-field"
                  value={form.subject}
                  onChange={(e) => setForm({ ...form, subject: e.target.value })}
                  placeholder="How can we help?"
                />
              </div>
              <div>
                <label className="label-text">Message</label>
                <textarea
                  required
                  minLength={10}
                  rows={5}
                  className="input-field"
                  value={form.message}
                  onChange={(e) => setForm({ ...form, message: e.target.value })}
                  placeholder="Write your inquiry in detail..."
                />
              </div>
              <button type="submit" disabled={submitting} className="btn-primary w-full sm:w-auto">
                <Send className="h-4 w-4" />
                {submitting ? 'Sending...' : 'Send Message'}
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
