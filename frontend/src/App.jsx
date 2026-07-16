import { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import './App.css'

const API_URL = 'http://localhost:8000/api'

function App() {
  const [prUrl, setPrUrl] = useState('')
  const [loading, setLoading] = useState(false)
  const [review, setReview] = useState(null)
  const [error, setError] = useState('')
  const [filter, setFilter] = useState('all')
  const [posting, setPosting] = useState(false)
  const [postResult, setPostResult] = useState(null)

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!prUrl.trim()) return

    setLoading(true)
    setError('')
    setReview(null)

    try {
      const response = await fetch(`${API_URL}/review`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pr_url: prUrl }),
      })

      if (!response.ok) {
        const data = await response.json()
        throw new Error(data.detail || 'Review failed')
      }

      const data = await response.json()
      setReview(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const getSeverityColor = (severity) => {
    switch (severity) {
      case 'error': return '#ef4444'
      case 'warning': return '#f59e0b'
      case 'info': return '#3b82f6'
      default: return '#6b7280'
    }
  }

  const getSeverityIcon = (severity) => {
    switch (severity) {
      case 'error': return 'X'
      case 'warning': return '!'
      case 'info': return 'i'
      default: return '-'
    }
  }

  const filteredComments = review?.comments?.filter(c => {
    if (filter === 'all') return true
    return c.severity === filter
  }) || []

  const handlePostReview = async (event = 'COMMENT') => {
    if (!review) return

    setPosting(true)
    setPostResult(null)

    try {
      const response = await fetch(`${API_URL}/post-review`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pr_url: prUrl,
          comments: review.comments,
          summary: review.summary,
          event,
        }),
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Failed to post review')
      }

      setPostResult(data)
    } catch (err) {
      setPostResult({ success: false, message: err.message })
    } finally {
      setPosting(false)
    }
  }

  const errorCount = review?.comments?.filter(c => c.severity === 'error').length || 0
  const warningCount = review?.comments?.filter(c => c.severity === 'warning').length || 0
  const infoCount = review?.comments?.filter(c => c.severity === 'info').length || 0

  return (
    <div className="app">
      <header className="header">
        <div className="header-left">
          <h1>DotNet Code Review</h1>
          <span className="ai-badge">AI Powered</span>
        </div>
        <span className="github-badge">GitHub</span>
      </header>

      <div className="input-section">
        <form onSubmit={handleSubmit} className="url-form">
          <input
            type="text"
            value={prUrl}
            onChange={(e) => setPrUrl(e.target.value)}
            placeholder="Paste GitHub Pull Request URL... (e.g., https://github.com/owner/repo/pull/123)"
            className="url-input"
            disabled={loading}
          />
          <button type="submit" className="review-btn" disabled={loading || !prUrl.trim()}>
            {loading ? 'Reviewing...' : 'Review'}
          </button>
        </form>
      </div>

      {error && (
        <div className="error-box">
          <span className="error-icon">!</span>
          {error}
        </div>
      )}

      {loading && (
        <div className="loading">
          <div className="spinner"></div>
          <p>Analyzing pull request...</p>
          <p className="loading-sub">Fetching files and reviewing code with AI</p>
        </div>
      )}

      {review && (
        <div className="results">
          <div className="pr-info">
            <div className="pr-header">
              <h2>{review.pr_title}</h2>
              <span className="pr-number">#{review.pr_number}</span>
            </div>
            <div className="pr-meta">
              <span>{review.repo_name}</span>
              <span>by {review.pr_author}</span>
              <span>{review.total_files} files reviewed</span>
            </div>
          </div>

          <div className="summary-box">
            <h3>Summary</h3>
            <ReactMarkdown>{review.summary}</ReactMarkdown>
          </div>

          <div className="post-review-section">
            <h3>Post Review to GitHub</h3>
            <p className="post-description">Post these comments as a review on the pull request</p>
            <div className="post-buttons">
              <button
                className="post-btn comment-btn"
                onClick={() => handlePostReview('COMMENT')}
                disabled={posting || review.total_comments === 0}
              >
                {posting ? 'Posting...' : 'Post as Comment'}
              </button>
              <button
                className="post-btn approve-btn"
                onClick={() => handlePostReview('APPROVE')}
                disabled={posting || review.total_comments === 0}
              >
                {posting ? 'Posting...' : 'Approve & Comment'}
              </button>
              <button
                className="post-btn request-changes-btn"
                onClick={() => handlePostReview('REQUEST_CHANGES')}
                disabled={posting || review.total_comments === 0}
              >
                {posting ? 'Posting...' : 'Request Changes'}
              </button>
            </div>
            {postResult && (
              <div className={`post-result ${postResult.success ? 'success' : 'error'}`}>
                {postResult.success ? (
                  <>
                    <span className="result-icon">V</span>
                    {postResult.message}
                  </>
                ) : (
                  <>
                    <span className="result-icon">X</span>
                    {postResult.message}
                  </>
                )}
              </div>
            )}
          </div>

          <div className="stats">
            <div className="stat error-stat" onClick={() => setFilter(filter === 'error' ? 'all' : 'error')}>
              <span className="stat-count">{errorCount}</span>
              <span className="stat-label">Errors</span>
            </div>
            <div className="stat warning-stat" onClick={() => setFilter(filter === 'warning' ? 'all' : 'warning')}>
              <span className="stat-count">{warningCount}</span>
              <span className="stat-label">Warnings</span>
            </div>
            <div className="stat info-stat" onClick={() => setFilter(filter === 'info' ? 'all' : 'info')}>
              <span className="stat-count">{infoCount}</span>
              <span className="stat-label">Info</span>
            </div>
            <div className="stat total-stat">
              <span className="stat-count">{review.total_comments}</span>
              <span className="stat-label">Total</span>
            </div>
          </div>

          {filter !== 'all' && (
            <div className="filter-info">
              Filtering: {filter} <button onClick={() => setFilter('all')} className="clear-filter">Show All</button>
            </div>
          )}

          <div className="comments-list">
            {filteredComments.length === 0 ? (
              <div className="no-issues">
                <span className="check-icon">V</span>
                <p>No issues found! Code looks good.</p>
              </div>
            ) : (
              filteredComments.map((comment, idx) => (
                <div key={idx} className="comment-card">
                  <div className="comment-header">
                    <span
                      className="severity-badge"
                      style={{ background: getSeverityColor(comment.severity) }}
                    >
                      <span className="severity-icon">{getSeverityIcon(comment.severity)}</span>
                      {comment.severity.toUpperCase()}
                    </span>
                    <span className="comment-file">{comment.file}</span>
                    <span className="comment-line">Line {comment.line}</span>
                  </div>
                  <div className="comment-body">
                    <p className="comment-text">{comment.comment}</p>
                    {comment.suggestion && (
                      <div className="suggestion">
                        <span className="suggestion-label">Suggestion:</span>
                        <p>{comment.suggestion}</p>
                      </div>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {!review && !loading && !error && (
        <div className="placeholder">
          <div className="placeholder-icon">{"</>"}</div>
          <h2>AI Code Review for .NET Core</h2>
          <p>Paste a GitHub Pull Request link to get instant AI-powered code review</p>
          <div className="features">
            <div className="feature">
              <span className="feature-icon">N</span>
              <span>Naming Conventions</span>
            </div>
            <div className="feature">
              <span className="feature-icon">S</span>
              <span>SOLID Principles</span>
            </div>
            <div className="feature">
              <span className="feature-icon">D</span>
              <span>DRY / Duplication</span>
            </div>
            <div className="feature">
              <span className="feature-icon">M</span>
              <span>Method Length</span>
            </div>
            <div className="feature">
              <span className="feature-icon">X</span>
              <span>Security Issues</span>
            </div>
            <div className="feature">
              <span className="feature-icon">P</span>
              <span>Performance</span>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

export default App
