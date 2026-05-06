import React from 'react';

interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
  hint?: string;
  icon?: React.ReactNode;
  required?: boolean;
}

interface SelectProps extends React.SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
  error?: string;
  hint?: string;
  required?: boolean;
  options: { value: string; label: string }[];
}

interface TextareaProps extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string;
  error?: string;
  hint?: string;
  required?: boolean;
}

const labelClass = 'block text-sm font-medium text-slate-700 mb-1.5';
const inputClass = 'w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-400 transition-all placeholder:text-slate-400';
const errorClass = 'mt-1.5 text-xs text-red-500';
const hintClass = 'mt-1.5 text-xs text-slate-500';

export const Input: React.FC<InputProps> = ({ label, error, hint, icon, required, className = '', ...props }) => {
  return (
    <div>
      {label && (
        <label className={labelClass}>
          {label}{required && <span className="text-red-500 ml-1">*</span>}
        </label>
      )}
      <div className="relative">
        {icon && (
          <div className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400">
            {icon}
          </div>
        )}
        <input
          {...props}
          className={`${inputClass} ${icon ? 'pl-10' : ''} ${error ? 'border-red-300 focus:border-red-400 focus:ring-red-500/20' : ''} ${className}`}
        />
      </div>
      {error && <p className={errorClass}>{error}</p>}
      {hint && !error && <p className={hintClass}>{hint}</p>}
    </div>
  );
};

export const Select: React.FC<SelectProps> = ({ label, error, hint, required, options, className = '', ...props }) => {
  return (
    <div>
      {label && (
        <label className={labelClass}>
          {label}{required && <span className="text-red-500 ml-1">*</span>}
        </label>
      )}
      <select
        {...props}
        className={`${inputClass} ${error ? 'border-red-300' : ''} ${className} cursor-pointer`}
      >
        {options.map((opt) => (
          <option key={opt.value} value={opt.value}>{opt.label}</option>
        ))}
      </select>
      {error && <p className={errorClass}>{error}</p>}
      {hint && !error && <p className={hintClass}>{hint}</p>}
    </div>
  );
};

export const Textarea: React.FC<TextareaProps> = ({ label, error, hint, required, className = '', ...props }) => {
  return (
    <div>
      {label && (
        <label className={labelClass}>
          {label}{required && <span className="text-red-500 ml-1">*</span>}
        </label>
      )}
      <textarea
        {...props}
        rows={props.rows || 3}
        className={`${inputClass} resize-none ${error ? 'border-red-300' : ''} ${className}`}
      />
      {error && <p className={errorClass}>{error}</p>}
      {hint && !error && <p className={hintClass}>{hint}</p>}
    </div>
  );
};
