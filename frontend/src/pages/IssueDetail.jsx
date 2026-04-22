import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { apiService } from '../services/api';
import SuggestionCard from '../components/SuggestionCard';
import LoadingSpinner from '../components/LoadingSpinner';

const IssueDetail = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const [issue, setIssue] = useState(null);
  const [suggestions, setSuggestions] = useState([]);
  const [developers, setDevelopers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [suggestionsLoading, setSuggestionsLoading] = useState(false);
  const [assigning, setAssigning] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);
  const [showAssignModal, setShowAssignModal] = useState(false);
  const [selectedDeveloper, setSelectedDeveloper] = useState('');

  useEffect(() => {
    loadIssueDetails();
    loadDevelopers();
  }, [id]);

  const loadIssueDetails = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await apiService.fetchIssues();
      const foundIssue = data.find((i) => i.id === parseInt(id));
      if (foundIssue) {
        setIssue(foundIssue);
        loadSuggestions(foundIssue.id);
      } else {
        setError('Issue not found');
      }
    } catch (err) {
      setError('Failed to load issue details');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const loadSuggestions = async (issueId) => {
    try {
      setSuggestionsLoading(true);
      const data = await apiService.getSolutionSuggestions(issueId);
      setSuggestions(data.suggestions || []);
    } catch (err) {
      console.error('Failed to load suggestions:', err);
      setSuggestions([]);
    } finally {
      setSuggestionsLoading(false);
    }
  };

  const loadDevelopers = async () => {
    try {
      const data = await apiService.fetchDevelopers();
      setDevelopers(data);
    } catch (err) {
      console.error('Failed to load developers:', err);
    }
  };

  const handleAssign = async () => {
    if (!selectedDeveloper) {
      setError('Please select a developer');
      return;
    }

    try {
      setAssigning(true);
      setError(null);
      await apiService.assignIssue(parseInt(id), parseInt(selectedDeveloper));
      setSuccess('Issue assigned successfully!');
      setShowAssignModal(false);
      setTimeout(() => setSuccess(null), 3000);
    } catch (err) {
      setError('Failed to assign issue. Make sure the backend supports this endpoint.');
      console.error(err);
    } finally {
      setAssigning(false);
    }
  };

  const formatDate = (dateString) => {
    if (!dateString) return 'N/A';
    const date = new Date(dateString);
    return date.toLocaleString('en-US', {
      year: 'numeric',
      month: 'long',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  if (error && !issue) {
    return (
      <div className="min-h-screen bg-gray-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
          <div className="card">
            <div className="text-center py-12">
              <div className="text-red-400 text-6xl mb-4">⚠️</div>
              <h3 className="text-lg font-medium text-gray-900 mb-2">Error</h3>
              <p className="text-gray-500 mb-4">{error}</p>
              <button onClick={() => navigate('/')} className="btn-primary">
                Back to Dashboard
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Back Button */}
        <button
          onClick={() => navigate('/')}
          className="mb-6 text-gray-600 hover:text-gray-900 flex items-center space-x-2 transition-colors"
        >
          <span>←</span>
          <span>Back to Dashboard</span>
        </button>

        {/* Success/Error Messages */}
        {success && (
          <div className="mb-6 bg-green-50 border border-green-200 text-green-800 px-4 py-3 rounded-lg">
            {success}
          </div>
        )}
        {error && (
          <div className="mb-6 bg-red-50 border border-red-200 text-red-800 px-4 py-3 rounded-lg">
            {error}
          </div>
        )}

        {/* Issue Information */}
        <div className="card mb-8">
          <div className="flex justify-between items-start mb-6">
            <div className="flex-1">
              <h1 className="text-3xl font-bold text-gray-900 mb-2">{issue?.title}</h1>
              <div className="flex items-center space-x-4 text-sm text-gray-500">
                <span>Issue #{issue?.github_issue_id}</span>
                <span className="px-2 py-1 bg-gray-100 rounded-full">
                  {issue?.state}
                </span>
                {issue?.priority_score > 0 && (
                  <span className="px-2 py-1 bg-yellow-100 text-yellow-800 rounded-full">
                    Priority: {issue.priority_score}
                  </span>
                )}
              </div>
            </div>
            <button
              onClick={() => setShowAssignModal(true)}
              className="btn-primary"
            >
              Assign Developer
            </button>
          </div>

          <div className="space-y-4">
            <div>
              <h3 className="text-sm font-medium text-gray-700 mb-2">Description</h3>
              <p className="text-gray-600 whitespace-pre-wrap bg-gray-50 p-4 rounded-md">
                {issue?.description || 'No description provided'}
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-4 border-t border-gray-200">
              <div>
                <h3 className="text-sm font-medium text-gray-700 mb-1">Created Date</h3>
                <p className="text-gray-600">{formatDate(issue?.github_created_at)}</p>
              </div>
              <div>
                <h3 className="text-sm font-medium text-gray-700 mb-1">GitHub URL</h3>
                <a
                  href={issue?.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-primary-600 hover:text-primary-800 transition-colors"
                >
                  View on GitHub →
                </a>
              </div>
            </div>
          </div>
        </div>

        {/* AI Suggestions Section */}
        <div className="mb-8">
          <div className="flex items-center justify-between mb-6">
            <div>
              <h2 className="text-2xl font-bold text-gray-900">AI Suggestions</h2>
              <p className="text-gray-600 mt-1">
                Similar historical issues and their solutions
              </p>
            </div>
            {suggestionsLoading && <LoadingSpinner />}
          </div>

          {suggestionsLoading ? (
            <div className="card">
              <div className="flex justify-center items-center py-12">
                <LoadingSpinner />
              </div>
            </div>
          ) : suggestions.length > 0 ? (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {suggestions.map((suggestion, index) => (
                <SuggestionCard key={index} suggestion={suggestion} />
              ))}
            </div>
          ) : (
            <div className="card">
              <div className="text-center py-12">
                <div className="text-gray-400 text-6xl mb-4">🤖</div>
                <h3 className="text-lg font-medium text-gray-900 mb-2">
                  No similar issues found
                </h3>
                <p className="text-gray-500">
                  The AI couldn't find similar historical issues above the similarity threshold.
                </p>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Assign Developer Modal */}
      {showAssignModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-lg shadow-xl max-w-md w-full p-6">
            <h3 className="text-xl font-bold text-gray-900 mb-4">Assign Developer</h3>
            <div className="mb-4">
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Select Developer
              </label>
              <select
                value={selectedDeveloper}
                onChange={(e) => setSelectedDeveloper(e.target.value)}
                className="w-full border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-primary-500"
              >
                <option value="">Choose a developer...</option>
                {developers.map((dev) => (
                  <option key={dev.id} value={dev.id}>
                    {dev.name} ({dev.github_username}) - {dev.skillset}
                  </option>
                ))}
              </select>
            </div>
            <div className="flex space-x-3">
              <button
                onClick={() => {
                  setShowAssignModal(false);
                  setSelectedDeveloper('');
                }}
                className="btn-secondary flex-1"
              >
                Cancel
              </button>
              <button
                onClick={handleAssign}
                disabled={assigning || !selectedDeveloper}
                className="btn-primary flex-1 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {assigning ? 'Assigning...' : 'Assign'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default IssueDetail;
