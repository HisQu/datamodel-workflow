import { createContext, useContext } from "react";

/** The review response carries the server's comment limit; never invent a client default. */
export const ReviewCommentLimitContext = createContext<number | undefined>(undefined);
export const useReviewCommentLimit = () => useContext(ReviewCommentLimitContext);
