import React, { useState } from 'react';
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { Eye, EyeOff, ShieldCheck } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import api, { getApiErrorMessage } from '../../services/api';
import { Button, Card } from '../../components/ui/Primitives';

export function LoginPage() {
  const { login } = useAuth();
  const { addToast } = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const [serverError, setServerError] = useState('');
  const [showPassword, setShowPassword] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm();

  const onSubmit = async (values) => {
    setServerError('');
    try {
      const user = await login(values.email, values.password);
      addToast('Signed in successfully.', 'success');
      const fallback = user?.role === 'admin' ? '/admin/dashboard' : '/app/dashboard';
      const target = location.state?.from?.pathname || fallback;
      navigate(target, { replace: true });
    } catch (err) {
      setServerError(getApiErrorMessage(err, 'Invalid email or password.'));
    }
  };

  return (
    <div className="min-h-[80vh] flex items-center justify-center px-4 py-12">
      <Card className="max-w-md w-full p-8">
        <div className="flex items-center gap-2 text-navy font-semibold text-lg mb-2">
          <ShieldCheck className="w-6 h-6 text-primary" />
          <span>Sign in to VerifiAI</span>
        </div>
        <p className="text-sm text-textSecondary mb-6">
          Access your news analysis workspace and verification history.
        </p>

        {serverError && (
          <div className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-danger">
            {serverError}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label htmlFor="email" className="block text-sm font-medium text-navy mb-1">
              Email Address
            </label>
            <input
              id="email"
              type="email"
              autoComplete="email"
              {...register('email', { required: 'Email is required.' })}
              className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm focus:border-primary"
            />
            {errors.email && <p className="text-xs text-danger mt-1">{errors.email.message}</p>}
          </div>

          <div>
            <div className="flex items-center justify-between mb-1">
              <label htmlFor="password" className="block text-sm font-medium text-navy">
                Password
              </label>
              <Link to="/forgot-password" className="text-xs text-primary hover:underline">
                Forgot password?
              </Link>
            </div>
            <div className="relative">
              <input
                id="password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
                {...register('password', { required: 'Password is required.' })}
                className="w-full px-3 py-2 pr-10 rounded-lg border border-borderSubtle text-sm focus:border-primary"
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                className="absolute right-2.5 top-2.5 text-slate-400 hover:text-navy"
              >
                {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
            {errors.password && (
              <p className="text-xs text-danger mt-1">{errors.password.message}</p>
            )}
          </div>

          <Button type="submit" disabled={isSubmitting} className="w-full">
            {isSubmitting ? 'Signing in...' : 'Sign In'}
          </Button>
        </form>

        <p className="mt-5 text-center text-sm text-textSecondary">
          New to VerifiAI?{' '}
          <Link to="/register" className="text-primary font-medium hover:underline">
            Create an account
          </Link>
        </p>
      </Card>
    </div>
  );
}

export function RegisterPage() {
  const { register: registerUser } = useAuth();
  const { addToast } = useToast();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState('');
  const [showPassword, setShowPassword] = useState(false);

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors, isSubmitting },
  } = useForm();

  const onSubmit = async (values) => {
    setServerError('');
    try {
      await registerUser(values.fullName, values.email, values.password);
      addToast('Account created! Please sign in.', 'success');
      navigate('/login');
    } catch (err) {
      setServerError(getApiErrorMessage(err, 'Registration failed.'));
    }
  };

  return (
    <div className="min-h-[80vh] flex items-center justify-center px-4 py-12">
      <Card className="max-w-md w-full p-8">
        <div className="flex items-center gap-2 text-navy font-semibold text-lg mb-2">
          <ShieldCheck className="w-6 h-6 text-primary" />
          <span>Create VerifiAI Account</span>
        </div>
        <p className="text-sm text-textSecondary mb-6">
          Register to analyze articles, verify claims, and download reports.
        </p>

        {serverError && (
          <div className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-danger">
            {serverError}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label htmlFor="fullName" className="block text-sm font-medium text-navy mb-1">
              Full Name
            </label>
            <input
              id="fullName"
              type="text"
              {...register('fullName', {
                required: 'Full name is required.',
                minLength: { value: 2, message: 'Minimum 2 characters.' },
              })}
              className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm"
            />
            {errors.fullName && (
              <p className="text-xs text-danger mt-1">{errors.fullName.message}</p>
            )}
          </div>

          <div>
            <label htmlFor="reg-email" className="block text-sm font-medium text-navy mb-1">
              Email Address
            </label>
            <input
              id="reg-email"
              type="email"
              {...register('email', { required: 'Email is required.' })}
              className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm"
            />
            {errors.email && <p className="text-xs text-danger mt-1">{errors.email.message}</p>}
          </div>

          <div>
            <label htmlFor="reg-password" className="block text-sm font-medium text-navy mb-1">
              Password
            </label>
            <div className="relative">
              <input
                id="reg-password"
                type={showPassword ? 'text' : 'password'}
                {...register('password', {
                  required: 'Password is required.',
                  minLength: { value: 8, message: 'Minimum 8 characters.' },
                  validate: (val) =>
                    (/[A-Z]/.test(val) && /[a-z]/.test(val) && /[0-9]/.test(val)) ||
                    'Include uppercase, lowercase, and a number.',
                })}
                className="w-full px-3 py-2 pr-10 rounded-lg border border-borderSubtle text-sm"
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                className="absolute right-2.5 top-2.5 text-slate-400 hover:text-navy"
              >
                {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
            <p className="text-[11px] text-textSecondary mt-1">
              At least 8 characters with uppercase, lowercase, and a number.
            </p>
            {errors.password && (
              <p className="text-xs text-danger mt-1">{errors.password.message}</p>
            )}
          </div>

          <div>
            <label htmlFor="confirmPassword" className="block text-sm font-medium text-navy mb-1">
              Confirm Password
            </label>
            <input
              id="confirmPassword"
              type="password"
              {...register('confirmPassword', {
                validate: (val) => val === watch('password') || 'Passwords do not match.',
              })}
              className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm"
            />
            {errors.confirmPassword && (
              <p className="text-xs text-danger mt-1">{errors.confirmPassword.message}</p>
            )}
          </div>

          <Button type="submit" disabled={isSubmitting} className="w-full">
            {isSubmitting ? 'Creating account...' : 'Create Account'}
          </Button>
        </form>

        <p className="mt-5 text-center text-sm text-textSecondary">
          Already have an account?{' '}
          <Link to="/login" className="text-primary font-medium hover:underline">
            Sign in
          </Link>
        </p>
      </Card>
    </div>
  );
}

export function ForgotPasswordPage() {
  const { addToast } = useToast();
  const [email, setEmail] = useState('');
  const [loading, setLoading] = useState(false);
  const [devToken, setDevToken] = useState('');
  const [done, setDone] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await api.post('/auth/forgot-password', { email });
      setDevToken(res.data?.data?.resetToken || '');
      setDone(true);
      addToast('Reset request processed.', 'success');
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Unable to process reset request.'), 'error');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-[75vh] flex items-center justify-center px-4 py-12">
      <Card className="max-w-md w-full p-8 space-y-4">
        <h1 className="text-xl font-bold text-navy">Forgot Password</h1>
        <p className="text-sm text-textSecondary">
          Enter your registered email address to generate a password reset token.
        </p>
        <form onSubmit={handleSubmit} className="space-y-4">
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm"
          />
          <Button type="submit" disabled={loading} className="w-full">
            {loading ? 'Submitting...' : 'Request Reset Token'}
          </Button>
        </form>
        {done && (
          <div className="p-3 rounded-lg bg-blue-50 border border-blue-200 text-xs text-navy space-y-2">
            <p>If an active account matches that email, a reset token has been generated.</p>
            {devToken && (
              <div>
                <p className="font-semibold">Local Development Reset Token:</p>
                <code className="block break-all bg-white p-1.5 rounded border mt-1">{devToken}</code>
                <Link
                  to={`/reset-password?token=${encodeURIComponent(devToken)}`}
                  className="inline-block mt-2 text-primary font-medium hover:underline"
                >
                  Proceed to Reset Password →
                </Link>
              </div>
            )}
          </div>
        )}
      </Card>
    </div>
  );
}

export function ResetPasswordPage() {
  const { addToast } = useToast();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [token, setToken] = useState(searchParams.get('token') || '');
  const [newPassword, setNewPassword] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      await api.post('/auth/reset-password', { token, newPassword });
      addToast('Password reset successfully. Please sign in.', 'success');
      navigate('/login');
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Password reset failed.'), 'error');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-[75vh] flex items-center justify-center px-4 py-12">
      <Card className="max-w-md w-full p-8 space-y-4">
        <h1 className="text-xl font-bold text-navy">Reset Password</h1>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-navy mb-1">Reset Token</label>
            <input
              type="text"
              required
              value={token}
              onChange={(e) => setToken(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-navy mb-1">New Password</label>
            <input
              type="password"
              required
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm"
            />
          </div>
          <Button type="submit" disabled={loading} className="w-full">
            {loading ? 'Updating...' : 'Reset Password'}
          </Button>
        </form>
      </Card>
    </div>
  );
}
