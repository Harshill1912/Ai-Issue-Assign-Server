import axios from 'axios';

const API_BASE_URL = 'http://127.0.0.1:8000';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// API Service Functions
export const apiService = {
  // Fetch all issues
  fetchIssues: async (state = 'open') => {
    try {
      const response = await api.get('/issues', {
        params: { state, limit: 100 },
      });
      return response.data;
    } catch (error) {
      console.error('Error fetching issues:', error);
      throw error;
    }
  },

  // Fetch single issue details
  fetchIssueDetails: async (issueId) => {
    try {
      const response = await api.get(`/issues/${issueId}`);
      return response.data;
    } catch (error) {
      console.error('Error fetching issue details:', error);
      throw error;
    }
  },

  // Get AI solution suggestions
  getSolutionSuggestions: async (issueId) => {
    try {
      const response = await api.get(`/suggest-solution/${issueId}`);
      return response.data;
    } catch (error) {
      console.error('Error fetching suggestions:', error);
      throw error;
    }
  },

  // Fetch all developers
  fetchDevelopers: async () => {
    try {
      const response = await api.get('/developers');
      return response.data;
    } catch (error) {
      console.error('Error fetching developers:', error);
      throw error;
    }
  },

  // Assign issue to developer
  assignIssue: async (issueId, developerId, autoAssignGitHub = false) => {
    try {
      const response = await api.post('/assign-issue', null, {
        params: {
          issue_id: issueId,
          developer_id: developerId,
          auto_assign_github: autoAssignGitHub,
        },
      });
      return response.data;
    } catch (error) {
      console.error('Error assigning issue:', error);
      throw error;
    }
  },

  // Fetch issues from GitHub (automatically assigns issues by default)
  fetchIssuesFromGitHub: async (state = 'open', autoAssign = true, autoAssignGitHub = false) => {
    try {
      const response = await api.post('/fetch-issues', null, {
        params: { 
          state,
          auto_assign: autoAssign,
          auto_assign_github: autoAssignGitHub,
          use_workload_balancing: true,
          use_priority: true
        },
      });
      return response.data;
    } catch (error) {
      console.error('Error fetching issues from GitHub:', error);
      throw error;
    }
  },

  // Get assignments
  fetchAssignments: async (developerId = null, state = 'open') => {
    try {
      const params = { state };
      if (developerId) params.developer_id = developerId;
      const response = await api.get('/assignments', { params });
      return response.data;
    } catch (error) {
      console.error('Error fetching assignments:', error);
      throw error;
    }
  },

  // Search assignments by developer name/username
  searchAssignmentsByDeveloper: async (developerName = null, developerUsername = null, state = 'open') => {
    try {
      const params = { state };
      if (developerName) params.developer_name = developerName;
      if (developerUsername) params.developer_username = developerUsername;
      const response = await api.get('/assignments/search', { params });
      return response.data;
    } catch (error) {
      console.error('Error searching assignments:', error);
      throw error;
    }
  },
};

export default api;
