# Đưa ảnh chụp lên chính nhánh tạm này.
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add -- *.png || exit 0
git commit -qm "Ảnh chụp" || exit 0
for _ in 1 2 3 4 5 6; do git pull -q --rebase && git push -q && exit 0; sleep 5; done
