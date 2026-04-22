import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { apiService } from '../services/api';
import IssueTable from '../components/IssueTable';
import LoadingSpinner from '../components/LoadingSpinner';

const Dashboard = () => {
  const [issues, setIssues] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [fetching, setFetching] = useState(false);

  const loadIssues = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await apiService.fetchIssues('open');
      setIssues(data);
    } catch (err) {
      setError('Failed to load issues. Make sure the backend server is running.');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const fetchFromGitHub = async () => {
    try {
      setFetching(true);
      setError(null);
      await apiService.fetchIssuesFromGitHub('open');
      // Reload issues after fetching
      await loadIssues();
    } catch (err) {
      setError('Failed to fetch issues from GitHub. Check your configuration.');
      console.error(err);
    } finally {
      setFetching(false);
    }
  };

  useEffect(() => {
    loadIssues();
  }, []);

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Header */}
        <div className="mb-8">
          <div className="flex justify-between items-center mb-4">
            <div>
              <h1 className="text-3xl font-bold text-gray-900">Dashboard</h1>
              <p className="text-gray-600 mt-1">Manage and analyze GitHub issues with AI</p>
            </div>
            <div className="flex space-x-3">
              <Link
                to="/team"
                className="btn-secondary flex items-center space-x-2"
              >
                <span>👥</span>
                <span>Team Assignments</span>
              </Link>
              <button
                onClick={fetchFromGitHub}
                disabled={fetching}
                className="btn-primary flex items-center space-x-2 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {fetching ? (
                  <>
                    <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
                    <span>Fetching...</span>
                  </>
                ) : (
                  <>
                    <span>🔄</span>
                    <span>Fetch from GitHub</span>
                  </>
                )}
              </button>
            </div>
          </div>
        </div>

        {/* Error Message */}
        {error && (
          <div className="mb-6 bg-red-50 border border-red-200 text-red-800 px-4 py-3 rounded-lg">
            <p className="font-medium">Error</p>
            <p className="text-sm">{error}</p>
          </div>
        )}

        {/* Stats */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
          <div className="card">
            <div className="flex items-center">
              <div className="flex-shrink-0 bg-primary-100 rounded-lg p-3">
                <span className="text-2xl">📋</span>
              </div>
              <div className="ml-4">
                <p className="text-sm font-medium text-gray-500">Total Issues</p>
                <p className="text-2xl font-bold text-gray-900">{issues.length}</p>
              </div>
            </div>
          </div>

          <div className="card">
            <div className="flex items-center">
              <div className="flex-shrink-0 bg-green-100 rounded-lg p-3">
                <span className="text-2xl">✅</span>
              </div>
              <div className="ml-4">
                <p className="text-sm font-medium text-gray-500">Open Issues</p>
                <p className="text-2xl font-bold text-gray-900">
                  {issues.filter((i) => i.state === 'open').length}
                </p>
              </div>
            </div>
          </div>

          <div className="card">
            <div className="flex items-center">
              <div className="flex-shrink-0 bg-blue-100 rounded-lg p-3">
                <span className="text-2xl">🔍</span>
              </div>
              <div className="ml-4">
                <p className="text-sm font-medium text-gray-500">With Priority</p>
                <p className="text-2xl font-bold text-gray-900">
                  {issues.filter((i) => i.priority_score > 0).length}
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Issues Table */}
        <IssueTable issues={issues} loading={loading} />
      </div>
    </div>
  );
};

export default Dashboard;
