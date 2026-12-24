set -e
mkdir git-smoke
cd git-smoke
../git init
../git config user.name SrvrOS
../git config user.email test@example.invalid
echo alpha > sample.txt
../git add sample.txt
../git status --short
../git commit -m first
echo beta >> sample.txt
../git diff
../git add sample.txt
../git commit -m second
../git log --oneline
echo GIT_HISTORY_OK
../git branch topic
../git checkout topic
echo topic > topic.txt
../git add topic.txt
../git commit -m topic
../git checkout master
echo main > main.txt
../git add main.txt
../git commit -m main
../git merge -m combined topic
../git log --oneline -5
../git diff --exit-code HEAD
../git status --short
../git show HEAD:topic.txt
../git show HEAD:main.txt
echo GIT_MERGE_OK
