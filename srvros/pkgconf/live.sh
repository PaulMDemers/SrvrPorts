set -e
recipe=$1
patch -p1 -i $recipe/srvros.patch
cp $recipe/config.h libpkgconf/config.h
cp $recipe/base.pc base.pc
cp $recipe/demo.pc demo.pc
sh $recipe/build.sh live
sh $recipe/smoke.sh
