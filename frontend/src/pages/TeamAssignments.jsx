import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { apiService } from '../services/api';
import LoadingSpinner from '../components/LoadingSpinner';

const TeamAssignments = () => {
  const [assignments, setAssignments] = useState([]);
  const [developers, setDevelopers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedDeveloper, setSelectedDeveloper] = useState('');
  const [filterState, setFilterState] = useState('open');

  useEffect(() => {
    loadDevelopers();
    loadAssignments();
  }, []);

  useEffect(() => {
    // Reload assignments when filter changes
    loadAssignments();
  }, [selectedDeveloper, filterState]);

  const loadDevelopers = async () => {
    try {
      const data = await apiService.fetchDevelopers();
      setDevelopers(data);
    } catch (err) {
      console.error('Failed to load developers:', err);
    }
  };

  const loadAssignments = async () => {
    try {
      setLoading(true);
      setError(null);
      
      let data;
      if (selectedDeveloper) {
        // Search by selected developer
        const dev = developers.find(d => d.id === parseInt(selectedDeveloper));
        if (dev) {
          data = await apiService.searchAssignmentsByDeveloper(
            dev.name,
            null,
            filterState
          );
        } else {
          data = [];
        }
      } else if (searchTerm) {
        // Search by name or username
        data = await apiService.searchAssignmentsByDeveloper(
          searchTerm,
          searchTerm,
          filterState
        );
      } else {
        // Get all assignments
        data = await apiService.fetchAssignments(null, filterState);
      }
      
      setAssignments(data);
    } catch (err) {
      setError('Failed to load assignments. Make sure the backend server is running.');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleSearch = (e) => {
    e.preventDefault();
    loadAssignments();
  };

  const formatDate = (dateString) => {
    if (!dateString) return 'N/A';
    const date = new Date(dateString);
    return date.toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  const getStatusBadge = (status) => {
    if (!status) return <span className="px-2 py-1 text-xs font-medium rounded-full bg-gray-100 text-gray-800">N/A</span>;
    
    const styles = {
      open: 'bg-green-100 text-green-800',
      closed: 'bg-gray-100 text-gray-800',
    };
    const statusLower = String(status).toLowerCase();
    return (
      <span
        className={`px-2 py-1 text-xs font-medium rounded-full ${
          styles[statusLower] || styles.closed
        }`}
      >
        {status}
      </span>
    );
  };

  const getSkillsetBadge = (skillset) => {
    if (!skillset) return <span className="px-2 py-1 text-xs font-medium rounded-full bg-gray-100 text-gray-800">N/A</span>;
    
    const colors = {
      frontend: 'bg-blue-100 text-blue-800',
      backend: 'bg-purple-100 text-purple-800',
      database: 'bg-yellow-100 text-yellow-800',
      devops: 'bg-red-100 text-red-800',
      ai: 'bg-indigo-100 text-indigo-800',
    };
    const skillsetLower = String(skillset).toLowerCase();
    return (
      <span
        className={`px-2 py-1 text-xs font-medium rounded-full ${
          colors[skillsetLower] || 'bg-gray-100 text-gray-800'
        }`}
      >
        {skillset}
      </span>
    );
  };

  // Group assignments by developer
  const groupedByDeveloper = assignments.reduce((acc, assignment) => {
    const key = assignment.developer_name;
    if (!acc[key]) {
      acc[key] = {
        developer: {
          name: assignment.developer_name,
          username: assignment.developer_username,
          skillset: assignment.developer_skillset,
          id: assignment.developer_id,
        },
        assignments: [],
      };
    }
    acc[key].assignments.push(assignment);
    return acc;
  }, {});

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Header */}
        <div className="mb-8">
          <div className="flex justify-between items-center mb-4">
            <div>
              <h1 className="text-3xl font-bold text-gray-900">Team Assignments</h1>
              <p className="text-gray-600 mt-1">View which team member is working on which issues</p>
            </div>
            <Link
              to="/"
              className="btn-secondary flex items-center space-x-2"
            >
              <span>←</span>
              <span>Back to Dashboard</span>
            </Link>
          </div>
        </div>

        {/* Error Message */}
        {error && (
          <div className="mb-6 bg-red-50 border border-red-200 text-red-800 px-4 py-3 rounded-lg">
            <p className="font-medium">Error</p>
            <p className="text-sm">{error}</p>
          </div>
        )}

        {/* Search and Filter Section */}
        <div className="card mb-6">
          <form onSubmit={handleSearch} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {/* Developer Dropdown */}
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Filter by Developer
                </label>
                <select
                  value={selectedDeveloper}
                  onChange={(e) => {
                    setSelectedDeveloper(e.target.value);
                    setSearchTerm('');
                  }}
                  className="w-full border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-primary-500"
                >
                  <option value="">All Developers</option>
                  {developers.map((dev) => (
                    <option key={dev.id} value={dev.id}>
                      {dev.name} ({dev.github_username})
                    </option>
                  ))}
                </select>
              </div>

              {/* Search by Name */}
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Search by Name/Username
                </label>
                <input
                  type="text"
                  value={searchTerm}
                  onChange={(e) => {
                    setSearchTerm(e.target.value);
                    setSelectedDeveloper('');
                  }}
                  placeholder="Enter developer name or username..."
                  className="w-full border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-primary-500"
                />
              </div>

              {/* State Filter */}
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Issue State
                </label>
                <select
                  value={filterState}
                  onChange={(e) => setFilterState(e.target.value)}
                  className="w-full border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-primary-500"
                >
                  <option value="open">Open</option>
                  <option value="closed">Closed</option>
                  <option value="all">All</option>
                </select>
              </div>
            </div>
          </form>
        </div>

        {/* Stats */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
          <div className="card">
            <div className="flex items-center">
              <div className="flex-shrink-0 bg-primary-100 rounded-lg p-3">
                <span className="text-2xl">👥</span>
              </div>
              <div className="ml-4">
                <p className="text-sm font-medium text-gray-500">Team Members</p>
                <p className="text-2xl font-bold text-gray-900">{developers.length}</p>
              </div>
            </div>
          </div>

          <div className="card">
            <div className="flex items-center">
              <div className="flex-shrink-0 bg-green-100 rounded-lg p-3">
                <span className="text-2xl">📋</span>
              </div>
              <div className="ml-4">
                <p className="text-sm font-medium text-gray-500">Total Assignments</p>
                <p className="text-2xl font-bold text-gray-900">{assignments.length}</p>
              </div>
            </div>
          </div>

          <div className="card">
            <div className="flex items-center">
              <div className="flex-shrink-0 bg-blue-100 rounded-lg p-3">
                <span className="text-2xl">✅</span>
              </div>
              <div className="ml-4">
                <p className="text-sm font-medium text-gray-500">Active Developers</p>
                <p className="text-2xl font-bold text-gray-900">
                  {Object.keys(groupedByDeveloper).length}
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Assignments List */}
        {loading ? (
          <div className="card">
            <div className="flex justify-center items-center py-12">
              <LoadingSpinner />
            </div>
          </div>
        ) : assignments.length === 0 ? (
          <div className="card">
            <div className="text-center py-12">
              <div className="text-gray-400 text-6xl mb-4">👥</div>
              <h3 className="text-lg font-medium text-gray-900 mb-2">No assignments found</h3>
              <p className="text-gray-500">
                {selectedDeveloper || searchTerm
                  ? 'Try adjusting your search filters.'
                  : 'No issues have been assigned yet.'}
              </p>
            </div>
          </div>
        ) : (
          <div className="space-y-6">
            {/* Grouped View by Developer */}
            {Object.values(groupedByDeveloper).map((group, index) => (
              <div key={index} className="card">
                <div className="border-b border-gray-200 pb-4 mb-4">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center space-x-3">
                      <div className="w-12 h-12 bg-primary-100 rounded-full flex items-center justify-center">
                        <span className="text-xl">👤</span>
                      </div>
                      <div>
                        <h3 className="text-lg font-bold text-gray-900">
                          {group.developer.name}
                        </h3>
                        <div className="flex items-center space-x-2 mt-1">
                          <span className="text-sm text-gray-500">
                            @{group.developer.username}
                          </span>
                          {getSkillsetBadge(group.developer.skillset)}
                          <span className="text-sm text-gray-500">
                            • {group.assignments.length} issue{group.assignments.length !== 1 ? 's' : ''}
                          </span>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>

                {/* Issues assigned to this developer */}
                <div className="overflow-x-auto">
                  <table className="min-w-full divide-y divide-gray-200">
                    <thead className="bg-gray-50">
                      <tr>
                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                          Issue #
                        </th>
                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                          Title
                        </th>
                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                          Status
                        </th>
                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                          Priority
                        </th>
                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                          Assigned At
                        </th>
                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                          Actions
                        </th>
                      </tr>
                    </thead>
                    <tbody className="bg-white divide-y divide-gray-200">
                      {group.assignments.map((assignment) => (
                        <tr key={assignment.assignment_id} className="hover:bg-gray-50">
                          <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">
                            #{assignment.issue_number}
                          </td>
                          <td className="px-6 py-4 text-sm text-gray-900 max-w-md">
                            <div className="truncate" title={assignment.issue_title}>
                              {assignment.issue_title}
                            </div>
                          </td>
                          <td className="px-6 py-4 whitespace-nowrap">
                            {getStatusBadge(assignment.issue_state)}
                          </td>
                          <td className="px-6 py-4 whitespace-nowrap">
                            {assignment.issue_priority_score > 0 ? (
                              <span className="text-sm font-medium text-yellow-600">
                                {assignment.issue_priority_score}
                              </span>
                            ) : (
                              <span className="text-sm text-gray-400">-</span>
                            )}
                          </td>
                          <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                            {formatDate(assignment.assigned_at)}
                          </td>
                          <td className="px-6 py-4 whitespace-nowrap text-sm font-medium">
                            <Link
                              to={`/issue/${assignment.issue_id}`}
                              className="text-primary-600 hover:text-primary-900 transition-colors"
                            >
                              View
                            </Link>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default TeamAssignments;
