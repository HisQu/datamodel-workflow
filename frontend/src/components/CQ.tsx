import React, { useState, useEffect } from "react";
import { PlusIcon, TrashIcon, ArrowDownTrayIcon } from '@heroicons/react/20/solid';

interface CQProps {
    competency_questions: string[];
    regestId?: string; 
}

const CQ: React.FC<CQProps> = ({ competency_questions, regestId }) => {
    const [questions, setQuestions] = useState<string[]>(competency_questions);
    const [newQuestion, setNewQuestion] = useState<string>("");
    const [isUpdating, setIsUpdating] = useState<boolean>(false);
    const [updateMessage, setUpdateMessage] = useState<{type: 'success' | 'error', message: string} | null>(null);

    // Update local state when props change (e.g., when switching between regests)
    useEffect(() => {
        setQuestions(competency_questions);
    }, [competency_questions]);

    const handleRemoveQuestion = async (index: number) => {
        const updatedQuestions = [...questions];
        updatedQuestions.splice(index, 1);
        setQuestions(updatedQuestions);
        
        // Update backend after removing a question
        await updateCompetencyQuestions(updatedQuestions);
    };

    const handleAddQuestion = async (e: React.FormEvent) => {
        e.preventDefault();
        if (newQuestion.trim() !== "") {
            const updatedQuestions = [...questions, newQuestion];
            setQuestions(updatedQuestions);
            setNewQuestion("");
            
            // Update backend after adding a new question
            await updateCompetencyQuestions(updatedQuestions);
        }
    };

    const updateCompetencyQuestions = async (updatedQuestions: string[]) => {
        if (!regestId) {
            setUpdateMessage({
                type: 'error',
                message: 'No regest ID provided for update'
            });
            return;
        }

        setIsUpdating(true);
        try {
            const dataToSend = {
                competency_questions: updatedQuestions,
            };
            console.log("Updating competency questions for regest:", regestId);
            console.log("Data to send:", dataToSend);

            // Send data to backend
            const response = await fetch(`/api/regests/update/${regestId}`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(dataToSend),
            });

            const result = await response.json();
            if (response.ok) {
                console.log("Competency questions updated successfully:", result);
                setUpdateMessage({
                    type: 'success',
                    message: 'Questions updated successfully'
                });
                
                // Clear success message after 3 seconds
                setTimeout(() => setUpdateMessage(null), 3000);
            } else {
                console.error("Error updating competency questions:", result);
                setUpdateMessage({
                    type: 'error',
                    message: `Error: ${result.error || 'Failed to update questions'}`
                });
            }
        } catch (error) {
            console.error("Error sending data:", error);
            setUpdateMessage({
                type: 'error',
                message: `Error: ${error instanceof Error ? error.message : 'Unknown error occurred'}`
            });
        } finally {
            setIsUpdating(false);
        }
    };

    return (
        <div>
            <div className="px-4 sm:px-0">
                <h3 className="text-base font-semibold text-gray-900">Competency Questions</h3>
                <button 
                    type="button"
                    onClick={() => console.log("Load from CQ Manager, to be implemented")}
                    className="inline-flex items-center gap-1 mt-3 rounded-md border border-blue-300 px-3 py-1.5 text-sm font-medium shadow-sm text-blue-700 bg-blue-50 hover:bg-blue-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                >
                    <ArrowDownTrayIcon className="h-4 w-4" />
                    Fragen laden
                </button>
            </div>
            
            <div className="mt-6 border-t border-gray-100">
                {updateMessage && (
                    <div className={`mt-3 p-3 rounded-md ${updateMessage.type === 'success' ? 'bg-green-50 text-green-700' : 'bg-red-50 text-red-700'}`}>
                        {updateMessage.message}
                    </div>
                )}
                
                <div className="px-4 py-6 sm:px-0">
                    <ul role="list" className="divide-y divide-gray-100">
                        {questions.map((cq, index) => (
                            <li key={index} className="flex justify-between py-4">
                                <p className="text-sm text-gray-500">{cq}</p>
                                <button 
                                    onClick={() => handleRemoveQuestion(index)}
                                    className="ml-2 text-gray-400 hover:text-red-500 transition-colors"
                                    title="Remove question"
                                    disabled={isUpdating}
                                >
                                    <TrashIcon className="h-5 w-5" />
                                </button>
                            </li>
                        ))}
                    </ul>
                    
                    {/* Add new question form */}
                    <form onSubmit={handleAddQuestion} className="mt-6 flex">
                        <input
                            type="text"
                            value={newQuestion}
                            onChange={(e) => setNewQuestion(e.target.value)}
                            placeholder="Neue Frage hier hinzufügen"
                            className="flex-1 rounded-md border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                            disabled={isUpdating}
                        />
                        <button
                            type="submit"
                            className="ml-3 inline-flex items-center gap-1 rounded-md bg-indigo-600 px-3 py-2 text-sm font-semibold text-white shadow-sm hover:bg-indigo-500 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600 disabled:bg-indigo-300"
                            disabled={isUpdating || newQuestion.trim() === ''}
                        >
                            {isUpdating ? (
                                <svg className="h-4 w-4 animate-spin" viewBox="0 0 24 24">
                                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                                </svg>
                            ) : (
                                <PlusIcon className="h-4 w-4" />
                            )}
                            Add
                        </button>
                    </form>
                </div>
            </div>
        </div>
    );
};

export default CQ;