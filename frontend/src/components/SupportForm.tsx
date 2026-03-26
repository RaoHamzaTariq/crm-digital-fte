'use client';

import React, { useState, useEffect } from 'react';

// Urgent keywords for auto-detection
const URGENT_KEYWORDS = ['urgent', 'broken', 'down', 'critical', 'lawsuit', 'emergency', 'asap', 'not working'];

// Support categories
const CATEGORIES = [
  { value: 'technical', label: 'Technical Issue' },
  { value: 'billing', label: 'Billing' },
  { value: 'account', label: 'Account' },
  { value: 'feature', label: 'Feature Request' },
  { value: 'other', label: 'Other' },
];

export default function SupportForm() {
  const [formData, setFormData] = useState({
    name: '',
    email: '',
    subject: '',
    category: 'technical',
    priority: 'normal',
    message: '',
  });

  const [status, setStatus] = useState<'idle' | 'loading' | 'success' | 'error'>('idle');
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [ticketId, setTicketId] = useState('');
  const [responseTime, setResponseTime] = useState('');
  const [autoPriority, setAutoPriority] = useState(false);

  // Real-time priority detection
  useEffect(() => {
    const hasUrgent = URGENT_KEYWORDS.some(word => formData.message.toLowerCase().includes(word));
    if (hasUrgent && formData.priority !== 'high') {
      setFormData(prev => ({ ...prev, priority: 'high' }));
      setAutoPriority(true);
    } else if (!hasUrgent && autoPriority) {
      setFormData(prev => ({ ...prev, priority: 'normal' }));
      setAutoPriority(false);
    }
  }, [formData.message, autoPriority]);

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
    const { name, value } = e.target;
    setFormData(prev => ({ ...prev, [name]: value }));
    if (errors[name]) {
      setErrors(prev => ({ ...prev, [name]: '' }));
    }
  };

  const validate = () => {
    const newErrors: Record<string, string> = {};
    if (formData.name.trim().length < 2) newErrors.name = 'Name must be at least 2 characters';
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(formData.email)) newErrors.email = 'Invalid email';
    if (formData.subject.trim().length < 5) newErrors.subject = 'Subject must be at least 5 characters';
    if (formData.message.trim().length < 10) newErrors.message = 'Message must be at least 10 characters';
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!validate()) return;

    setStatus('loading');
    try {
      const res = await fetch('http://localhost:8000/support/submit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(formData),
      });

      if (!res.ok) throw new Error('Submission failed');

      const data = await res.json();
      setTicketId(data.ticket_id);
      setResponseTime(data.estimated_response_time);
      setStatus('success');
      setFormData({ name: '', email: '', subject: '', category: 'technical', priority: 'normal', message: '' });
      setAutoPriority(false);
    } catch {
      setStatus('error');
    }
  };

  const handleReset = () => {
    setStatus('idle');
    setTicketId('');
    setResponseTime('');
  };

  // Success State
  if (status === 'success') {
    return (
      <div className="min-h-screen bg-neutral-950 flex items-center justify-center p-4">
        <div className="w-full max-w-md bg-neutral-900 border border-neutral-800 rounded-xl p-8 text-center">
          <div className="w-16 h-16 mx-auto mb-4 rounded-full bg-green-500/10 flex items-center justify-center">
            <svg className="w-8 h-8 text-green-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
            </svg>
          </div>
          <h2 className="text-xl font-semibold text-white mb-2">Request Submitted!</h2>
          <p className="text-neutral-400 mb-6">We&apos;ll get back to you soon.</p>
          
          <div className="bg-neutral-800 rounded-lg p-4 mb-6">
            <p className="text-xs text-neutral-500 mb-1">Ticket ID</p>
            <p className="font-mono text-cyan-400 mb-3">{ticketId}</p>
            <p className="text-xs text-neutral-500 mb-1">Expected Response</p>
            <p className="text-green-400 font-medium">{responseTime}</p>
          </div>

          <button
            onClick={handleReset}
            className="w-full bg-cyan-500 hover:bg-cyan-600 text-black font-semibold py-3 rounded-lg transition-colors"
          >
            Submit Another Request
          </button>
        </div>
      </div>
    );
  }

  // Form State
  return (
    <div className="min-h-screen bg-neutral-950 py-12 px-4">
      <div className="max-w-xl mx-auto">
        {/* Header */}
        <div className="text-center mb-8">
          <h1 className="text-3xl font-bold text-white mb-2">Customer Support</h1>
          <p className="text-neutral-400">We typically respond within 24 hours.</p>
        </div>

        {/* Form Card */}
        <div className="bg-neutral-900 border border-neutral-800 rounded-xl p-6">
          <form onSubmit={handleSubmit} className="space-y-5">
            {/* Name */}
            <div>
              <label className="block text-sm text-neutral-400 mb-1.5">Name *</label>
              <input
                type="text"
                name="name"
                value={formData.name}
                onChange={handleChange}
                className={`w-full bg-neutral-800 border ${errors.name ? 'border-red-500' : 'border-neutral-700'} rounded-lg px-4 py-2.5 text-white placeholder-neutral-500 focus:outline-none focus:border-cyan-500 transition-colors`}
                placeholder="John Doe"
              />
              {errors.name && <p className="text-red-400 text-sm mt-1">{errors.name}</p>}
            </div>

            {/* Email */}
            <div>
              <label className="block text-sm text-neutral-400 mb-1.5">Email *</label>
              <input
                type="email"
                name="email"
                value={formData.email}
                onChange={handleChange}
                className={`w-full bg-neutral-800 border ${errors.email ? 'border-red-500' : 'border-neutral-700'} rounded-lg px-4 py-2.5 text-white placeholder-neutral-500 focus:outline-none focus:border-cyan-500 transition-colors`}
                placeholder="john@example.com"
              />
              {errors.email && <p className="text-red-400 text-sm mt-1">{errors.email}</p>}
            </div>

            {/* Subject */}
            <div>
              <label className="block text-sm text-neutral-400 mb-1.5">Subject *</label>
              <input
                type="text"
                name="subject"
                value={formData.subject}
                onChange={handleChange}
                className={`w-full bg-neutral-800 border ${errors.subject ? 'border-red-500' : 'border-neutral-700'} rounded-lg px-4 py-2.5 text-white placeholder-neutral-500 focus:outline-none focus:border-cyan-500 transition-colors`}
                placeholder="Brief description"
              />
              {errors.subject && <p className="text-red-400 text-sm mt-1">{errors.subject}</p>}
            </div>

            {/* Category & Priority */}
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm text-neutral-400 mb-1.5">Category</label>
                <select
                  name="category"
                  value={formData.category}
                  onChange={handleChange}
                  className="w-full bg-neutral-800 border border-neutral-700 rounded-lg px-4 py-2.5 text-white focus:outline-none focus:border-cyan-500 transition-colors"
                >
                  {CATEGORIES.map(cat => (
                    <option key={cat.value} value={cat.value}>{cat.label}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm text-neutral-400 mb-1.5">Priority</label>
                <div className="relative">
                  <select
                    name="priority"
                    value={formData.priority}
                    onChange={handleChange}
                    className="w-full bg-neutral-800 border border-neutral-700 rounded-lg px-4 py-2.5 text-white focus:outline-none focus:border-cyan-500 transition-colors appearance-none"
                  >
                    <option value="low">Low</option>
                    <option value="normal">Normal</option>
                    <option value="high">High</option>
                    <option value="urgent">Urgent</option>
                  </select>
                  {formData.priority === 'high' && autoPriority && (
                    <span className="absolute right-3 top-1/2 -translate-y-1/2 text-xs bg-orange-500/10 text-orange-400 px-2 py-0.5 rounded border border-orange-500/30">
                      Auto
                    </span>
                  )}
                </div>
              </div>
            </div>

            {/* Auto Priority Banner */}
            {autoPriority && (
              <div className="bg-orange-500/10 border border-orange-500/30 rounded-lg p-3 flex items-start gap-2">
                <svg className="w-5 h-5 text-orange-400 flex-shrink-0 mt-0.5" fill="currentColor" viewBox="0 0 20 20">
                  <path fillRule="evenodd" d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z" clipRule="evenodd" />
                </svg>
                <div>
                  <p className="text-orange-400 font-medium text-sm">🚨 Urgent priority auto-detected</p>
                  <p className="text-neutral-400 text-xs mt-0.5">Your ticket will be prioritized.</p>
                </div>
              </div>
            )}

            {/* Message */}
            <div>
              <label className="block text-sm text-neutral-400 mb-1.5">Message *</label>
              <textarea
                name="message"
                value={formData.message}
                onChange={handleChange}
                rows={5}
                className={`w-full bg-neutral-800 border ${errors.message ? 'border-red-500' : 'border-neutral-700'} rounded-lg px-4 py-2.5 text-white placeholder-neutral-500 focus:outline-none focus:border-cyan-500 transition-colors resize-none`}
                placeholder="Describe your issue..."
              />
              {errors.message && <p className="text-red-400 text-sm mt-1">{errors.message}</p>}
            </div>

            {/* Submit Error */}
            {status === 'error' && (
              <div className="bg-red-500/10 border border-red-500/30 rounded-lg p-3 text-red-400 text-sm">
                Failed to submit. Please try again.
              </div>
            )}

            {/* Submit Button */}
            <button
              type="submit"
              disabled={status === 'loading'}
              className="w-full bg-cyan-500 hover:bg-cyan-600 disabled:opacity-50 disabled:cursor-not-allowed text-black font-semibold py-3 rounded-lg transition-colors flex items-center justify-center gap-2"
            >
              {status === 'loading' ? (
                <>
                  <svg className="animate-spin h-5 w-5" fill="none" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                  </svg>
                  Submitting...
                </>
              ) : (
                'Submit Request'
              )}
            </button>
          </form>
        </div>

        {/* Footer */}
        <p className="text-center text-neutral-500 text-sm mt-6">
          Need immediate help?{' '}
          <a href="mailto:support@company.com" className="text-cyan-400 hover:text-cyan-300">
            Contact us directly
          </a>
        </p>
      </div>
    </div>
  );
}
