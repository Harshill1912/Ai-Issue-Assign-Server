const SuggestionCard = ({ suggestion }) => {
  const getConfidenceColor = (score) => {
    if (score >= 0.7) return 'bg-green-100 text-green-800';
    if (score >= 0.5) return 'bg-yellow-100 text-yellow-800';
    return 'bg-orange-100 text-orange-800';
  };

  const getSkillsetBadge = (skillset) => {
    const colors = {
      frontend: 'bg-blue-100 text-blue-800',
      backend: 'bg-purple-100 text-purple-800',
      database: 'bg-green-100 text-green-800',
      devops: 'bg-red-100 text-red-800',
    };
    return (
      <span
        className={`px-2 py-1 text-xs font-medium rounded-full ${
          colors[skillset?.toLowerCase()] || 'bg-gray-100 text-gray-800'
        }`}
      >
        {skillset || 'N/A'}
      </span>
    );
  };

  return (
    <div className="card hover:shadow-md transition-shadow duration-200">
      <div className="flex justify-between items-start mb-4">
        <h4 className="text-lg font-semibold text-gray-900 flex-1 pr-4">
          {suggestion.title}
        </h4>
        <div
          className={`px-3 py-1 rounded-full text-sm font-medium ${getConfidenceColor(
            suggestion.similarity_score
          )}`}
        >
          {(suggestion.similarity_score * 100).toFixed(1)}% match
        </div>
      </div>

      <div className="space-y-3">
        <div>
          <p className="text-sm font-medium text-gray-700 mb-1">Suggested Solution:</p>
          <p className="text-sm text-gray-600 bg-gray-50 p-3 rounded-md">
            {suggestion.solution}
          </p>
        </div>

        <div className="flex items-center justify-between pt-2 border-t border-gray-200">
          <div>
            <p className="text-xs text-gray-500 mb-1">Skillset Required:</p>
            {getSkillsetBadge(suggestion.skillset_required)}
          </div>
          <div className="text-xs text-gray-500">
            ID: #{suggestion.historical_issue_id}
          </div>
        </div>
      </div>
    </div>
  );
};

export default SuggestionCard;
