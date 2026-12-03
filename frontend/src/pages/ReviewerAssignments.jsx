import { useEffect, useState } from "react";
import { api } from "../api";


export default function ReviewerAssignments(){

  const [assignments,setAssignments] = useState([]);


  useEffect(()=>{

    loadAssignments();

  },[]);



  async function loadAssignments(){

    try{

      const data =
        await api("/assignments/mine");

      setAssignments(data);


    }catch(err){

      alert(err.message);

    }

  }



  async function respond(id, action){

    try{


      await api(
        `/assignments/${id}/${action}`,
        {
          method:"POST"
        }
      );


      alert(
        `Assignment ${action}`
      );


      loadAssignments();



    }catch(err){

      alert(err.message);

    }

  }




  return(

    <div style={{padding:20}}>


      <h2>
        My Assignments
      </h2>



      {assignments.length===0 && (

        <p>
          No assignments found.
        </p>

      )}



      {assignments.map((a)=>(


        <div

          key={a.id}

          style={{
            border:"1px solid gray",
            padding:15,
            marginBottom:15
          }}

        >

          <h3>
            {a.paper_title}
          </h3>


          <p>
            Conference:
            {" "}
            {a.conference_name}
          </p>


          <p>
            Deadline:
            {" "}
            {a.deadline}
          </p>


          <p>
            Status:
            {" "}
            {a.status}
          </p>



          {a.status==="assigned" && (

            <>

            <button
              onClick={()=>
                respond(a.id,"accept")
              }
            >
              Accept
            </button>


            <button
              onClick={()=>
                respond(a.id,"decline")
              }
            >
              Decline
            </button>

            </>

          )}



        </div>


      ))}



    </div>

  );


}
