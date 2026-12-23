set -e
recipe=$1
patch -p1 -i $recipe/srvros.patch
cp $recipe/hello.c hello.c
cp $recipe/build-live.ninja build.ninja
sh $recipe/build.sh live
sh $recipe/smoke.sh
