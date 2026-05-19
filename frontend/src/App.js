import React, { useState } from 'react';
import axios from 'axios';
import './App.css';

function App() {
  const [email, setEmail] = useState('');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [history, setHistory] = useState([]);

  const handleVerify = async (e) => {
    e.preventDefault();
    if (!email.trim()) return;

    setLoading(true);
    setError('');
    setResult(null);

    try {
      const response = await axios.post('http://localhost:8000/verify', {
        email: email.trim()
      });
      setResult(response.data);
      // Add to history
      setHistory([response.data, ...history.slice(0, 4)]);
    } catch (err) {
      setError('Unable to verify email. Please check the backend is running.');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const getStatusIcon = (isValid) => {
    return isValid ? '✓' : '✕';
  };

  const getResultColor = (isValid) => {
    if (isValid) return 'success';
    if (result?.risk_level === 'high') return 'danger';
    return 'warning';
  };

  return (
    <div className="app-container">
      {/* Animated background */}
      <div className="background-elements">
        <div className="blob blob-1"></div>
        <div className="blob blob-2"></div>
        <div className="blob blob-3"></div>
      </div>

      <div className="content-wrapper">
        {/* Main Card */}
        <div className="main-card">
          <div className="card-header">
            <div className="icon-wrapper">
              <svg className="mail-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <rect x="2" y="4" width="20" height="16" rx="2"></rect>
                <path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"></path>
              </svg>
            </div>
            <div>
              <h1 className="main-title">Email Validator</h1>
              <p className="subtitle">Verify email deliverability instantly</p>
            </div>
          </div>

          <form onSubmit={handleVerify} className="verify-form">
            <div className="input-group">
              <input
                type="email"
                placeholder="Enter email address"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="email-input"
                disabled={loading}
              />
              <button
                type="submit"
                disabled={loading || !email.trim()}
                className={`verify-button ${loading ? 'loading' : ''}`}
              >
                <span className="button-text">
                  {loading ? (
                    <>
                      <span className="spinner"></span>
                      Verifying...
                    </>
                  ) : (
                    'Verify Email'
                  )}
                </span>
              </button>
            </div>
          </form>

          {error && (
            <div className="error-message">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <circle cx="12" cy="12" r="10"></circle>
                <line x1="12" y1="8" x2="12" y2="12"></line>
                <line x1="12" y1="16" x2="12.01" y2="16"></line>
              </svg>
              {error}
            </div>
          )}

          {result && (
            <div className="results-section">
              <div className={`result-banner ${getResultColor(result.is_valid)}`}>
                <div className="result-status">
                  <span className={`status-icon ${result.is_valid ? 'valid' : 'invalid'}`}>
                    {getStatusIcon(result.is_valid)}
                  </span>
                  <p className="result-message">{result.message}</p>
                </div>
              </div>

              <div className="verification-grid">
                <div className="verification-item">
                  <div className="check-box">
                    <span className={`check ${result.syntax_valid ? 'pass' : 'fail'}`}>
                      {getStatusIcon(result.syntax_valid)}
                    </span>
                  </div>
                  <div className="check-text">
                    <p className="check-label">Format</p>
                    <p className="check-value">{result.syntax_valid ? 'Valid' : 'Invalid'}</p>
                  </div>
                </div>

                <div className="verification-item">
                  <div className="check-box">
                    <span className={`check ${result.domain_exists ? 'pass' : 'fail'}`}>
                      {getStatusIcon(result.domain_exists)}
                    </span>
                  </div>
                  <div className="check-text">
                    <p className="check-label">Domain</p>
                    <p className="check-value">{result.domain_exists ? 'Exists' : 'Not Found'}</p>
                  </div>
                </div>

                <div className="verification-item">
                  <div className="check-box">
                    <span className={`check ${result.smtp_reachable ? 'pass' : 'fail'}`}>
                      {getStatusIcon(result.smtp_reachable)}
                    </span>
                  </div>
                  <div className="check-text">
                    <p className="check-label">Mailbox</p>
                    <p className="check-value">{result.smtp_reachable ? 'Verified' : 'Unverified'}</p>
                  </div>
                </div>

                <div className="verification-item">
                  <div className="check-box">
                    <span className={`risk-badge ${result.risk_level}`}>
                      {result.risk_level.charAt(0).toUpperCase()}
                    </span>
                  </div>
                  <div className="check-text">
                    <p className="check-label">Risk</p>
                    <p className="check-value">{result.risk_level.toUpperCase()}</p>
                  </div>
                </div>
              </div>

              <div className="bounce-risk-indicator">
                <div className="risk-header">
                  <span className="risk-label">Bounce Risk</span>
                  <span className={`risk-value ${result.bounce_risk ? 'high' : 'low'}`}>
                    {result.bounce_risk ? 'YES' : 'NO'}
                  </span>
                </div>
                <div className="risk-bar">
                  <div className={`risk-fill ${result.bounce_risk ? 'risky' : 'safe'}`}></div>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* History Section */}
        {history.length > 0 && (
          <div className="history-card">
            <h3 className="history-title">Recent Checks</h3>
            <div className="history-list">
              {history.map((item, index) => (
                <div
                  key={index}
                  className={`history-item ${item.is_valid ? 'valid' : 'invalid'}`}
                  onClick={() => setResult(item)}
                >
                  <span className={`history-status ${item.is_valid ? 'pass' : 'fail'}`}>
                    {getStatusIcon(item.is_valid)}
                  </span>
                  <span className="history-email">{item.email}</span>
                  <span className="history-risk">{item.risk_level}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default App;