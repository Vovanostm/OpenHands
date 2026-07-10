/**
 * Component for displaying RAG architectural context during planning
 */

import React, { useState } from 'react';
import type { RAGContext, ADRDocument, DesignPattern, TaskPlan, ExternalKnowledge } from '../../api/rag-service.api';

interface RAGContextViewerProps {
  context: RAGContext | null;
  loading?: boolean;
  error?: string;
  onRefresh?: () => void;
}

const ADRCard: React.FC<{ adr: ADRDocument }> = ({ adr }) => (
  <div className="border border-gray-300 dark:border-gray-600 rounded-lg p-4 mb-3 hover:shadow-md transition-shadow">
    <div className="flex items-start justify-between mb-2">
      <h4 className="font-semibold text-lg">{adr.title}</h4>
      <span className={`px-2 py-1 rounded text-sm ${
        adr.status === 'accepted' ? 'bg-green-100 text-green-800 dark:bg-green-800 dark:text-green-100' :
        adr.status === 'proposed' ? 'bg-yellow-100 text-yellow-800 dark:bg-yellow-800 dark:text-yellow-100' :
        'bg-gray-100 text-gray-800 dark:bg-gray-700 dark:text-gray-100'
      }`}>
        {adr.status}
      </span>
    </div>
    <div className="text-sm text-gray-600 dark:text-gray-400 mb-2">
      <span className="mr-4">Domain: {adr.domain}</span>
      {adr.adr_number && <span className="mr-4">ADR #{adr.adr_number}</span>}
      <span>Date: {adr.decision_date}</span>
    </div>
    {adr.tags && adr.tags.length > 0 && (
      <div className="flex flex-wrap gap-1 mb-2">
        {adr.tags.map((tag) => (
          <span key={tag} className="px-2 py-0.5 bg-blue-100 dark:bg-blue-900 text-blue-800 dark:text-blue-100 rounded text-xs">
            {tag}
          </span>
        ))}
      </div>
    )}
    <p className="text-sm text-gray-700 dark:text-gray-300 line-clamp-3">
      {adr.content}
    </p>
  </div>
);

const PatternCard: React.FC<{ pattern: DesignPattern }> = ({ pattern }) => (
  <div className="border border-purple-300 dark:border-purple-600 rounded-lg p-4 mb-3 hover:shadow-md transition-shadow">
    <h4 className="font-semibold text-lg mb-1">{pattern.name}</h4>
    <div className="text-sm text-gray-600 dark:text-gray-400 mb-2">
      <span className="mr-3">Type: {pattern.pattern_type}</span>
      <span className="text-xs">{pattern.file_path}:{pattern.line_number}</span>
    </div>
    <pre className="text-xs bg-gray-100 dark:bg-gray-800 p-2 rounded overflow-x-auto line-clamp-5">
      <code>{pattern.content}</code>
    </pre>
  </div>
);

const TaskPlanCard: React.FC<{ plan: TaskPlan }> = ({ plan }) => (
  <div className="border border-orange-300 dark:border-orange-600 rounded-lg p-4 mb-3 hover:shadow-md transition-shadow">
    <h4 className="font-semibold text-lg mb-1">{plan.title}</h4>
    <div className="text-sm text-gray-600 dark:text-gray-400 mb-2">
      <span className="mr-3">Type: {plan.task_type}</span>
      <span className={`px-2 py-0.5 rounded text-xs ${
        plan.complexity === 'high' ? 'bg-red-100 text-red-800 dark:bg-red-800 dark:text-red-100' :
        plan.complexity === 'medium' ? 'bg-yellow-100 text-yellow-800 dark:bg-yellow-800 dark:text-yellow-100' :
        'bg-green-100 text-green-800 dark:bg-green-800 dark:text-green-100'
      }`}>
        {plan.complexity} complexity
      </span>
    </div>
    {plan.technologies && plan.technologies.length > 0 && (
      <div className="flex flex-wrap gap-1 mb-2">
        {plan.technologies.map((tech) => (
          <span key={tech} className="px-2 py-0.5 bg-orange-100 dark:bg-orange-900 text-orange-800 dark:text-orange-100 rounded text-xs">
            {tech}
          </span>
        ))}
      </div>
    )}
    <p className="text-sm text-gray-700 dark:text-gray-300 line-clamp-3">
      {plan.content}
    </p>
  </div>
);

const KnowledgeCard: React.FC<{ knowledge: ExternalKnowledge }> = ({ knowledge }) => (
  <div className="border border-teal-300 dark:border-teal-600 rounded-lg p-4 mb-3 hover:shadow-md transition-shadow">
    <h4 className="font-semibold text-lg mb-1">{knowledge.title}</h4>
    <div className="text-sm text-gray-600 dark:text-gray-400 mb-2">
      <span className="mr-3">Category: {knowledge.category}</span>
      <span className="text-xs">Source: {knowledge.source}</span>
    </div>
    {knowledge.tags && knowledge.tags.length > 0 && (
      <div className="flex flex-wrap gap-1 mb-2">
        {knowledge.tags.map((tag) => (
          <span key={tag} className="px-2 py-0.5 bg-teal-100 dark:bg-teal-900 text-teal-800 dark:text-teal-100 rounded text-xs">
            {tag}
          </span>
        ))}
      </div>
    )}
    <p className="text-sm text-gray-700 dark:text-gray-300 line-clamp-3">
      {knowledge.content}
    </p>
  </div>
);

export const RAGContextViewer: React.FC<RAGContextViewerProps> = ({
  context,
  loading,
  error,
  onRefresh,
}) => {
  const [activeTab, setActiveTab] = useState<'adrs' | 'patterns' | 'plans' | 'knowledge'>('adrs');

  if (loading) {
    return (
      <div className="flex items-center justify-center p-8">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
        <span className="ml-3 text-gray-600 dark:text-gray-400">Loading architectural context...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-50 dark:bg-red-900/20 border border-red-300 dark:border-red-600 rounded-lg p-4">
        <p className="text-red-800 dark:text-red-200 font-semibold">Error loading context</p>
        <p className="text-red-600 dark:text-red-400 text-sm mt-1">{error}</p>
        {onRefresh && (
          <button
            onClick={onRefresh}
            className="mt-3 px-3 py-1 bg-red-600 hover:bg-red-700 text-white rounded text-sm"
          >
            Retry
          </button>
        )}
      </div>
    );
  }

  if (!context) {
    return (
      <div className="text-center p-8 text-gray-500 dark:text-gray-400">
        No architectural context available
      </div>
    );
  }

  const hasContent = context.adrs.length > 0 || context.patterns.length > 0 ||
                     context.past_plans.length > 0 || context.external_knowledge.length > 0;

  if (!hasContent) {
    return (
      <div className="text-center p-8 text-gray-500 dark:text-gray-400">
        No relevant architectural context found for this task
      </div>
    );
  }

  return (
    <div className="bg-white dark:bg-gray-900 rounded-lg shadow-sm border border-gray-200 dark:border-gray-700">
      <div className="border-b border-gray-200 dark:border-gray-700 p-4">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-xl font-bold text-gray-900 dark:text-gray-100">
            📚 Architectural Context
          </h3>
          {onRefresh && (
            <button
              onClick={onRefresh}
              className="px-3 py-1 text-sm bg-blue-600 hover:bg-blue-700 text-white rounded"
            >
              Refresh
            </button>
          )}
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => setActiveTab('adrs')}
            className={`px-4 py-2 rounded-t-lg font-medium transition-colors ${
              activeTab === 'adrs'
                ? 'bg-blue-100 dark:bg-blue-900 text-blue-800 dark:text-blue-100 border-b-2 border-blue-600'
                : 'text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800'
            }`}
          >
            ADRs ({context.adrs.length})
          </button>
          <button
            onClick={() => setActiveTab('patterns')}
            className={`px-4 py-2 rounded-t-lg font-medium transition-colors ${
              activeTab === 'patterns'
                ? 'bg-purple-100 dark:bg-purple-900 text-purple-800 dark:text-purple-100 border-b-2 border-purple-600'
                : 'text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800'
            }`}
          >
            Patterns ({context.patterns.length})
          </button>
          <button
            onClick={() => setActiveTab('plans')}
            className={`px-4 py-2 rounded-t-lg font-medium transition-colors ${
              activeTab === 'plans'
                ? 'bg-orange-100 dark:bg-orange-900 text-orange-800 dark:text-orange-100 border-b-2 border-orange-600'
                : 'text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800'
            }`}
          >
            Past Plans ({context.past_plans.length})
          </button>
          <button
            onClick={() => setActiveTab('knowledge')}
            className={`px-4 py-2 rounded-t-lg font-medium transition-colors ${
              activeTab === 'knowledge'
                ? 'bg-teal-100 dark:bg-teal-900 text-teal-800 dark:text-teal-100 border-b-2 border-teal-600'
                : 'text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800'
            }`}
          >
            Best Practices ({context.external_knowledge.length})
          </button>
        </div>
      </div>

      <div className="p-4 max-h-96 overflow-y-auto">
        {activeTab === 'adrs' && (
          <div>
            {context.adrs.length === 0 ? (
              <p className="text-gray-500 dark:text-gray-400 text-center py-4">No ADRs found</p>
            ) : (
              context.adrs.map((adr, idx) => <ADRCard key={idx} adr={adr} />)
            )}
          </div>
        )}

        {activeTab === 'patterns' && (
          <div>
            {context.patterns.length === 0 ? (
              <p className="text-gray-500 dark:text-gray-400 text-center py-4">No patterns found</p>
            ) : (
              context.patterns.map((pattern, idx) => <PatternCard key={idx} pattern={pattern} />)
            )}
          </div>
        )}

        {activeTab === 'plans' && (
          <div>
            {context.past_plans.length === 0 ? (
              <p className="text-gray-500 dark:text-gray-400 text-center py-4">No past plans found</p>
            ) : (
              context.past_plans.map((plan, idx) => <TaskPlanCard key={idx} plan={plan} />)
            )}
          </div>
        )}

        {activeTab === 'knowledge' && (
          <div>
            {context.external_knowledge.length === 0 ? (
              <p className="text-gray-500 dark:text-gray-400 text-center py-4">No best practices found</p>
            ) : (
              context.external_knowledge.map((knowledge, idx) => <KnowledgeCard key={idx} knowledge={knowledge} />)
            )}
          </div>
        )}
      </div>
    </div>
  );
};
