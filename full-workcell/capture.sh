#!/bin/sh
. ./env.sh
for stage in source target; do
    for task in 001 003; do
        py "$task-$stage" rollout.py "$task" "$stage"
    done
done
