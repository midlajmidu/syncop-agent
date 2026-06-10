import React from "react";
import { cn } from "./button";

interface SkeletonProps extends React.HTMLAttributes<HTMLDivElement> {}

export const Skeleton: React.FC<SkeletonProps> = ({ className, ...props }) => {
  return (
    <div
      className={cn(
        "animate-pulse rounded-md bg-muted/60 dark:bg-neutral-800",
        className
      )}
      {...props}
    />
  );
};
