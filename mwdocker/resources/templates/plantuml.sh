#!/bin/bash
# invoke plantuml
# WF 2020-10-22
# WF 2025-11-03 updates plantuml
# WF 2026-12-07 bash_messages from the script directory, jar of the 1.43 tree, exit code of java
# see https://gitweb.bitplan.com/?p=source/bash/mp;a=history;f=plantuml;h=c36a2e5961f2adef0c8cd439b11b0fc9b85373b9;hb=HEAD

# bash_messages from the script directory first, so that a copy deployed
# outside $HOME (e.g. /usr/local/src/plantuml) works for the webserver user
script_dir=$(dirname "$(readlink -f "$0")")
if ! type success &>/dev/null; then
  source "$script_dir/bash_messages" 2>/dev/null ||
    source "$HOME/source/bash/mp/bash_messages" || {
      echo "Error: bash_messages not found" >&2
      exit 1
    }
fi

#  plantuml version to use if not there yet
url=https://github.com/plantuml/plantuml/releases/download/v1.2025.9/plantuml-1.2025.9.jar
# jar file to use: PLANTUML_JAR or the one of the Diagrams extension of the 1.43 tree
jar=${PLANTUML_JAR:-/var/www/mediawiki/code143/extensions/Diagrams/plantuml.jar}
jarPath=$(dirname "$jar")
workdir="/tmp/plantuml"
mkdir -p $workdir

# create a log file
log=$workdir/plantuml.log
debug=true

# show usage
usage() {
  echo "Usage: $0 [OPTIONS] <inputfile>"
  echo ""
  echo "Wrapper script for PlantUML diagram generation"
  echo "as called by the MediaWiki Diagrams extension"
  echo ""
  echo "OPTIONS:"
  echo "  -tpng              Generate PNG output (default)"
  echo "  -tsvg              Generate SVG output"
  echo "  -output <dir>      Output directory"
  echo "  --check-jar        Download the jar if missing"
  echo "  --version          Show the PlantUML version"
  echo "  -h, --help         Show this help message"
  echo ""
  echo "ARGUMENTS:"
  echo "  <inputfile>        PlantUML source file"
  echo ""
  echo "ENVIRONMENT:"
  echo "  PLANTUML_JAR       jar to use, default $jar"
  echo ""
  echo "EXAMPLE:"
  echo "  $0 -tpng -output /tmp input.plantuml"
  echo ""
  echo "LOG:"
  echo "  Debug output is written to: $log"
  echo ""
  exit 1
}

# clear the log
clearlog() {
  if [ -f $log ]
  then
    rm $log
  fi
}

#
# log the given message
# param 1: msg - the message to log
#
dolog() {
  local l_msg="$1"
  echo "$l_msg" >> $log
}

# check and download jar if needed
check_jar() {
  if [ -f "$jar" ]; then
    return 0
  else
    chmod g+w "$jarPath" 2>/dev/null
    dolog "Downloading from: $url"
    wget $url -O "$jar" >> $log 2>&1
    dolog "wget return-code: $?"
    [ -f "$jar" ] && return 0 || return 1
  fi
}

# show plantuml version
show_version() {
  if [ ! -f "$jar" ]; then
    error "PlantUML jar not found at: $jar - run: $0 --check-jar to download it"
  fi
  action "PlantUML jar: $jar"
  /usr/bin/java -Djava.awt.headless=true -jar "$jar" -version
}

# remove existing log if any
clearlog

# $cmdArgs = [ "-t$outputFormat", '-output', dirname( $outputFilename ), $inputFilename ];
for var in "$@"
do
  dolog "param: $var"
  if [ -f "$var" ]
  then
     dolog "ls -l $var"
     ls -l "$var" >> $log
     cat "$var" >> $log
     b=$(basename "$var")
     # create a copy for inspection
     cp -p "$var" "$workdir/$b.bak"
  fi
done
format="-tpng"
ext=".png"
while [  "$1" != ""  ]
do
  option=$1
  shift
  case $option in
    -tpng)
      format=$option
      ext=".png"
    ;;
    -tsvg)
      format=$option
      ext=".svg"
    ;;
    -output)
     output=$1
     shift
    ;;
    --check-jar)
      check_jar
      exit $?
    ;;
    --version)
      show_version
      exit $?
    ;;
    -h|--help)
     usage
    ;;
   *)
     inputFilename=$option
    ;;
  esac
done

[ -z "$inputFilename" ] && usage
check_jar || error "PlantUML jar could not be obtained: $jar - try: $0 --check-jar"
[ -z "$output" ] && output=$(dirname "$inputFilename")

export GRAPHVIZ_DOT=/usr/bin/dot
dolog "GRAPHVIZ_DOT=$GRAPHVIZ_DOT"
ls -l $GRAPHVIZ_DOT >> $log 2>&1
dolog "/usr/bin/java -Djava.awt.headless=true -jar $jar $format -output $output $inputFilename"
/usr/bin/java -Djava.awt.headless=true -jar "$jar" $format -output "$output" "$inputFilename" >> $log 2>&1
exit_code=$?
dolog "java return-code: $exit_code"
bname=$(basename "$inputFilename")
plantfile="$output/${bname%.*}$ext"
dolog "plantfile=$plantfile"
ls -l "$plantfile" >> $log 2>&1
if [ $exit_code -ne 0 ]; then
  error "plantuml failed with return code $exit_code for $inputFilename, see $log" 0
  tail -5 $log >&2
fi
exit $exit_code
